import json

from agent import run_agent

with open("tickets.json") as f:
    tickets = json.load(f)

results = []
for ticket in tickets:
    try:
        result = run_agent(ticket)
    except Exception as exc:
        result = {
            "id": ticket["id"],
            "category": "error",
            "reply": str(exc),
            "tools_called": [],
            "hit_cap": False,
        }
    results.append(result)

    print("=" * 70)
    print(f"{result['id']}  |  {ticket['subject']}")
    print(f"Category: {result['category']}")
    print(f"Tools:    {', '.join(result['tools_called']) or 'none'}")
    print(f"Reply:    {result['reply']}")

with open("results.json", "w") as f:
    json.dump(results, f, indent=2)

print("=" * 70)
escalated = [r["id"] for r in results if "escalate_to_human" in r["tools_called"]]
print(f"Escalated: {len(escalated)}/{len(results)} tickets {escalated}")
print(f"Done: {len(results)} tickets, saved to results.json")