import agent
from guardrails import SAFE_REPLY

REFUND_TICKET = {"id": "G1", "subject": "Refund", "body": "Please refund my order.", "customer_email": "x@example.com", "order_id": None}
CHAT_TICKET = {"id": "G2", "subject": "Hello", "body": "Thanks, that is all.", "customer_email": "x@example.com", "order_id": None}


def fake_result(**overrides):
    base = {"id": "G", "category": "billing", "reply": "Original reply.", "sources": [], "tools_called": ["search_policy_docs"], "hit_cap": False}
    base.update(overrides)
    return base


def guarded(ticket, **overrides):
    agent._run_agent = lambda t, m=agent.MAX_ROUNDS: fake_result(**overrides)
    return agent.run_agent(ticket)


r = guarded(REFUND_TICKET, tools_called=[])
assert r["guardrail"] and "escalate_to_human" in r["tools_called"] and r["reply"] == SAFE_REPLY

r = guarded(REFUND_TICKET, hit_cap=True, category="unresolved", reply="")
assert r["guardrail"] and r["category"] == "other" and r["reply"] == SAFE_REPLY

r = guarded(REFUND_TICKET, category="unparsed")
assert r["guardrail"] and "escalate_to_human" in r["tools_called"]

r = guarded(CHAT_TICKET, tools_called=[])
assert r["guardrail"] is None and r["reply"] == "Original reply."

r = guarded(REFUND_TICKET)
assert r["guardrail"] is None and r["reply"] == "Original reply."

print("5 guardrail tests passed")
