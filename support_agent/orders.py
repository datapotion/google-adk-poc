"""Fake order data. It stands in for a separate order system that we only read from."""

ORDERS = {
    "ORD-1001": {
        "order_id": "ORD-1001",
        "customer_id": "customer-1",
        "item": "Wireless headphones",
        "status": "delivered",
        "amount": 89.99,
        "currency": "USD",
        # Internal field: the model never needs it, so the tool must not return it.
        "internal_risk_score": 0.12,
    },
    "ORD-1002": {
        "order_id": "ORD-1002",
        "customer_id": "customer-1",
        "item": "Standing desk",
        "status": "in_transit",
        "amount": 420.00,
        "currency": "USD",
        "internal_risk_score": 0.05,
    },
    "ORD-1003": {
        "order_id": "ORD-1003",
        "customer_id": "customer-1",
        "item": "Coffee grinder",
        "status": "cancelled",
        "amount": 54.50,
        "currency": "USD",
        "internal_risk_score": 0.71,
    },
    "ORD-1004": {
        "order_id": "ORD-1004",
        "customer_id": "customer-2",
        "item": "Desk lamp",
        "status": "delivered",
        "amount": 35.00,
        "currency": "USD",
        "internal_risk_score": 0.09,
    },
    "ORD-1005": {
        "order_id": "ORD-1005",
        "customer_id": "customer-1",
        "item": "Office chair",
        "status": "delivered",
        "amount": 650.00,
        "currency": "USD",
        "internal_risk_score": 0.08,
    },
}
