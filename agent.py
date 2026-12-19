import json
import logging
import os
import sys

from dotenv import load_dotenv
from groq import Groq

from agent_config import FUNCTIONS, SYSTEM_PROMPT, TOOLS
from guardrails import SAFE_REPLY, guardrail_reason

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("triage")
logging.getLogger("httpx").setLevel(logging.WARNING)

client = Groq(api_key=os.environ["GROQ_API_KEY"])
MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_ROUNDS = 8
FOLLOW_UP_PHRASES = ("follow up", "will review", "will investigate", "will complete", "will confirm", "processed by", "completed by", "look into")


def ticket_to_text(ticket: dict) -> str:
    return (
        f"Subject: {ticket['subject']}\n"
        f"Body: {ticket['body']}\n"
        f"Customer email: {ticket['customer_email']}\n"
        f"Order ID: {ticket['order_id'] or 'none'}"
    )


def parse_final(content: str | None) -> tuple[str, list[str], str]:
    text = (content or "").strip()
    if "REPLY:" not in text:
        return "unparsed", [], text
    head, reply = text.split("REPLY:", 1)
    category = "unparsed"
    sources = []
    for line in head.splitlines():
        if line.startswith("CATEGORY:"):
            category = line.split(":", 1)[1].strip().lower()
        elif line.startswith("SOURCES:"):
            raw = line.split(":", 1)[1]
            sources = [x.strip() for x in raw.split(",") if x.strip() and x.strip().lower() != "none"]
    return category, sources, reply.strip()


def run_tool(name: str, args: dict) -> dict:
    function = FUNCTIONS.get(name)
    if function is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return function(**args)
    except TypeError as exc:
        return {"error": f"Bad arguments for {name}: {exc}"}


def _run_agent(ticket: dict, max_rounds: int = MAX_ROUNDS) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": ticket_to_text(ticket)},
    ]
    tools_called = []
    customer_orders = []

    for round_number in range(1, max_rounds + 1):
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
        )
        message = response.choices[0].message

        if not message.tool_calls:
            category, sources, reply = parse_final(message.content)
            lowered = reply.lower()
            promised = ("teammate" in lowered or "human agent" in lowered) and any(p in lowered for p in FOLLOW_UP_PHRASES)
            promised = promised or (ticket["order_id"] is None and len(customer_orders) > 1)
            if promised and "escalate_to_human" not in tools_called:
                run_tool("escalate_to_human", {"reason": "Reply promised a teammate follow-up"})
                tools_called.append("escalate_to_human")
                log.warning("[%s] reply promised a teammate without escalating; auto-escalated", ticket["id"])
            return {
                "id": ticket["id"],
                "category": category,
                "reply": reply,
                "sources": sources,
                "tools_called": tools_called,
                "hit_cap": False,
            }

        messages.append(message)
        for call in message.tool_calls:
            args = json.loads(call.function.arguments)
            result = run_tool(call.function.name, args)
            log.info("[%s] round %d: %s(%s) -> %s", ticket["id"], round_number, call.function.name, args, result)
            tools_called.append(call.function.name)
            if call.function.name == "lookup_customer" and result.get("found"):
                customer_orders = result["order_ids"]
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result),
                }
            )

    log.warning("[%s] hit the %d-round cap, stopping", ticket["id"], max_rounds)
    return {
        "id": ticket["id"],
        "category": "unresolved",
        "reply": "",
        "tools_called": tools_called,
        "hit_cap": True,
    }


def run_agent(ticket: dict, max_rounds: int = MAX_ROUNDS) -> dict:
    result = _run_agent(ticket, max_rounds)
    result.setdefault("sources", [])
    reason = guardrail_reason(ticket, result)
    result["guardrail"] = reason
    if reason:
        log.warning("[%s] guardrail triggered: %s", ticket["id"], reason)
        if "escalate_to_human" not in result["tools_called"]:
            run_tool("escalate_to_human", {"reason": f"Guardrail: {reason}"})
            result["tools_called"].append("escalate_to_human")
        result["reply"] = SAFE_REPLY
        result["sources"] = []
        if result["category"] in ("unparsed", "unresolved"):
            result["category"] = "other"
    return result


if __name__ == "__main__":
    ticket_id = sys.argv[1] if len(sys.argv) > 1 else "T001"
    with open("tickets.json") as f:
        tickets = {t["id"]: t for t in json.load(f)}
    result = run_agent(tickets[ticket_id])
    print(json.dumps(result, indent=2))