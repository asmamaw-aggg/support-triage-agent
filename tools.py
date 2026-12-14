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