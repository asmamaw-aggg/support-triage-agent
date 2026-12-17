POLICY_KEYWORDS = (
    "refund", "charge", "charged", "billed", "payment", "deliver", "delivery",
    "ship", "shipping", "order", "cancel", "return", "warranty", "policy",
)

SAFE_REPLY = (
    "Thank you for contacting us. To make sure you get an accurate answer, "
    "a teammate will follow up with you."
)


def guardrail_reason(ticket: dict, result: dict) -> str | None:
    if result.get("hit_cap"):
        return "loop hit the round cap"
    if result.get("category") in ("unparsed", "unresolved"):
        return "low confidence: the agent's answer could not be parsed"
    text = f"{ticket.get('subject', '')} {ticket.get('body', '')}".lower()
    if not result.get("tools_called") and any(word in text for word in POLICY_KEYWORDS):
        return "no tools called on a policy-related ticket"
    return None
