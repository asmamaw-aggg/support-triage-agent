from tools import (
    check_refund_eligibility,
    classify_ticket_category,
    escalate_to_human,
    lookup_customer,
    lookup_order_status,
)
from rag import search_policy_docs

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
- For a charge problem with no order ID (such as being charged twice), do not use refund eligibility. Ask for the order ID so a teammate can review the charge. Before replying, call search_policy_docs for the billing rules so you can tell the customer what happens next, and cite the chunk.
- Never promise a refund unless check_refund_eligibility says eligible is true.
- Do not call a tool when the ticket does not need it. Bug reports and general questions need no lookup.
- If a tool returns not found, say so and ask the customer to double-check the ID.
- Call escalate_to_human when you are not confident in an answer: the customer could mean several orders, the question needs information you do not have, or the tool results conflict. Give a short reason, then still write a polite reply saying a teammate will follow up. Do not escalate tickets you can fully answer.
- If a retrieved policy chunk fully answers the question, answer from it, cite it, and do not escalate or say a teammate will review. Do not look up the customer's orders unless the answer depends on them.
- For any question about an account (email change, lockout, deletion), call search_policy_docs first, even when a human must complete the action, and cite the chunk. Tell the customer what the policy says about timing.
- If the policy says a human agent must complete the action the customer requested (account deletion, a refund), you must also call escalate_to_human so the request is recorded. Citing the policy alone does not complete the request.
- Category definitions: billing = charges, payments, invoices, and refunds of money. shipping = delivery, carriers, and where an order is. bug = app or website malfunctions. other = everything else, including questions about prices, pricing policies, accounts, and anything not covered by company policy.
- If the tool results fully answer the ticket (order status shown, refund not eligible, order not found), do not say a teammate will follow up. End by inviting the customer to reply if they need anything else.
- If your reply says a teammate will follow up, you must call escalate_to_human first. Never promise a teammate's follow-up without recording the escalation.
- If lookup_customer returns more than one order and the ticket does not say which order it is about, never pick one yourself. Call escalate_to_human, and in your reply ask the customer which order they mean.

- Before writing any reply that mentions a refund, deadline, delivery time, or policy rule, call search_policy_docs. State only rules that appear in the returned chunks.
- Always call search_policy_docs for tickets about a refund, a charge, or a late or undelivered order, and cite the chunk IDs you used in SOURCES. If your reply says anything is or is not allowed, or mentions a time limit, it must come from a retrieved chunk.
- If the returned chunks do not answer the question, say you cannot confirm it, do not guess, and call escalate_to_human.

When you are done, reply in plain text using exactly this format:
CATEGORY: <billing, shipping, bug, or other>
SOURCES: <chunk_id of every policy chunk you relied on, separated by commas, or none>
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
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "Hand the ticket to a human agent when you cannot resolve it confidently with the other tools.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "description": "One short sentence explaining why a human is needed.",
                    }
                },
                "required": ["reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_policy_docs",
            "description": "Search the company policy documents (refunds, shipping, billing, account, escalation). Use before stating any rule, deadline, or policy.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "A short question about the policy, for example: how long do customers have to request a refund",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "How many policy chunks to return. Default 2, maximum 3.",
                    },
                },
                "required": ["query"],
            },
        },
    },
]

FUNCTIONS = {
    "classify_ticket_category": classify_ticket_category,
    "lookup_order_status": lookup_order_status,
    "check_refund_eligibility": check_refund_eligibility,
    "lookup_customer": lookup_customer,
    "escalate_to_human": escalate_to_human,
    "search_policy_docs": search_policy_docs,
}