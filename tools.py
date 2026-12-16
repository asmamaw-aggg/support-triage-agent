ORDERS = {
    "A123": {"status": "shipped", "carrier": "DHL", "eta": "2026-12-18"},
    "A124": {"status": "processing", "carrier": None, "eta": None},
    "A125": {"status": "delivered", "carrier": "FedEx", "eta": "2026-12-10"},
    "B200": {"status": "cancelled", "carrier": None, "eta": None},
    "B201": {"status": "shipped", "carrier": "UPS", "eta": "2026-12-20"},
    "C300": {"status": "out_for_delivery", "carrier": "DHL", "eta": "2026-12-14"},
}


def lookup_order_status(order_id: str) -> dict:
    """Return the status of an order, or a not-found result."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"found": False, "order_id": order_id, "error": "Order not found"}
    return {"found": True, "order_id": order_id.strip().upper(), **order}


CUSTOMERS = {
    "sara@example.com": {"name": "Sara Bekele", "order_ids": ["A123", "B200"]},
    "dawit@example.com": {"name": "Dawit Alemu", "order_ids": ["A125"]},
    "meron@example.com": {"name": "Meron Tadesse", "order_ids": ["C300", "B201"]},
}


def lookup_customer(email: str) -> dict:
    """Return a customer's name and order IDs, or a not-found result."""
    customer = CUSTOMERS.get(email.strip().lower())
    if customer is None:
        return {"found": False, "email": email, "error": "Customer not found"}
    return {"found": True, "email": email.strip().lower(), **customer}


from datetime import date

CATEGORY_KEYWORDS = {
    "billing": ["charge", "charged", "billed", "billing", "payment", "invoice", "refund"],
    "shipping": ["ship", "shipping", "delivery", "deliver", "package", "tracking", "arrived"],
    "bug": ["crash", "crashes", "error", "bug", "freeze", "closes", "broken"],
}

REFUND_WINDOW_DAYS = 14


def classify_ticket_category(text: str) -> dict:
    """Classify a ticket as billing, shipping, bug, or other using keyword counts."""
    lowered = text.lower()
    scores = {
        category: sum(word in lowered for word in words)
        for category, words in CATEGORY_KEYWORDS.items()
    }
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return {"category": "other", "scores": scores}
    return {"category": best, "scores": scores}


def check_refund_eligibility(order_id: str) -> dict:
    """Check whether an order can be refunded, based on its status."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"found": False, "order_id": order_id, "error": "Order not found"}

    order_id = order_id.strip().upper()
    status = order["status"]

    if status == "cancelled":
        return {"found": True, "order_id": order_id, "eligible": True,
                "reason": "Order was cancelled; any charge will be refunded."}
    if status == "processing":
        return {"found": True, "order_id": order_id, "eligible": True,
                "reason": "Order has not shipped; it can be cancelled for a full refund."}
    if status in ("shipped", "out_for_delivery"):
        return {"found": True, "order_id": order_id, "eligible": False,
                "reason": "Order is in transit; a refund can be requested after delivery."}

    days_since = (date.today() - date.fromisoformat(order["eta"])).days
    if days_since <= REFUND_WINDOW_DAYS:
        return {"found": True, "order_id": order_id, "eligible": True,
                "reason": f"Delivered {days_since} days ago, within the {REFUND_WINDOW_DAYS}-day window."}
    return {"found": True, "order_id": order_id, "eligible": False,
            "reason": f"Delivered {days_since} days ago, outside the {REFUND_WINDOW_DAYS}-day window."}
    
    
ESCALATIONS = []


def escalate_to_human(reason: str) -> dict:
    """Hand the ticket to a human agent and record why."""
    ESCALATIONS.append(reason)
    return {"escalated": True, "reason": reason, "queue": "human_support"}