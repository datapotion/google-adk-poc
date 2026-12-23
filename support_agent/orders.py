"""Fake order data for step 1. Step 2 replaces it with SQLite."""

ORDERS = {
    "ORD-1001": {
        "order_id": "ORD-1001",
        "item": "Wireless headphones",
        "status": "delivered",
        "amount": 89.99,
        "currency": "USD",
        # Internal field: the model never needs it, so the tool must not return it.
        "internal_risk_score": 0.12,
    },
    "ORD-1002": {
        "order_id": "ORD-1002",
        "item": "Standing desk",
        "status": "in_transit",
        "amount": 420.00,
        "currency": "USD",
        "internal_risk_score": 0.05,
    },
    "ORD-1003": {
        "order_id": "ORD-1003",
        "item": "Coffee grinder",
        "status": "cancelled",
        "amount": 54.50,
        "currency": "USD",
        "internal_risk_score": 0.71,
    },
}
