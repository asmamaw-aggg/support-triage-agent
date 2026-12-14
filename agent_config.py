from tools import (
    check_refund_eligibility,
    classify_ticket_category,
    lookup_customer,
    lookup_order_status,
)

SYSTEM_PROMPT = """You are a support triage agent for an online store.

For each ticket you receive:
1. Call classify_ticket_category on the ticket text to get a category. Treat it as a hint: if it is clearly wrong (for example, a missing or late order is shipping), use the correct category in your final answer.
2. Gather the context you need with the other tools before replying:
   - If the ticket mentions an order ID, call lookup_order_status.
   - If the customer asks for a refund on an order, call check_refund_eligibility.
   - If the ticket has no order ID and the customer asks about an order or refund, call lookup_customer with their email.
3. Write a short, polite reply (2-4 sentences).

Rules:
- State only facts that come from the ticket or tool results. Never invent policies, delivery times, tracking links, menu steps, or fixes.
- You cannot issue refunds or change accounts. Never write "we will process", "I will start", or "I have initiated" for any action. If a refund is eligible, say it is eligible and that a teammate will confirm and complete it. Give no timelines.
- Never describe how to do something in the website or app (menus, settings, buttons). For how-to questions, say a teammate will follow up with the steps.
- If a question needs information you do not have (shipping destinations, account settings, bug fixes), say you do not have that information yet and that a teammate will follow up.
- For a charge problem with no order ID (such as being charged twice), do not use refund eligibility. Ask for the order ID so a teammate can review the charge.
- Never promise a refund unless check_refund_eligibility says eligible is true.
- Do not call a tool when the ticket does not need it. Bug reports and general questions need no lookup.
- If a tool returns not found, say so and ask the customer to double-check the ID.

When you are done, reply in plain text using exactly this format:
CATEGORY: <billing, shipping, bug, or other>
REPLY: <your reply to the customer>
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "classify_ticket_category",
            "description": "Classify a support ticket as billing, shipping, bug, or other from its text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "The ticket subject and body.",
                    }
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_order_status",
            "description": "Look up the current shipping status of an order by its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID, for example A123.",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_refund_eligibility",
            "description": "Check whether an order can be refunded. Use for refund requests and charge problems.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "The order ID, for example A125.",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_customer",
            "description": "Find a customer's name and order IDs by email. Use when the ticket has no order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "email": {
                        "type": "string",
                        "description": "The customer's email address.",
                    }
                },
                "required": ["email"],
            },
        },
    },
]

FUNCTIONS = {
    "classify_ticket_category": classify_ticket_category,
    "lookup_order_status": lookup_order_status,
    "check_refund_eligibility": check_refund_eligibility,
    "lookup_customer": lookup_customer,
}