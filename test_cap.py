from agent import run_agent

CONFUSING_TICKET = {
    "id": "TEST",
    "subject": "Everything is wrong",
    "body": (
        "Check every one of my orders, tell me the refund status of each one, "
        "and also look up my account again after each check."
    ),
    "customer_email": "sara@example.com",
    "order_id": None,
}

result = run_agent(CONFUSING_TICKET, max_rounds=3)
assert result["hit_cap"], "expected the loop to hit the cap"
print("PASS: loop stopped at the cap, tools called:", result["tools_called"])