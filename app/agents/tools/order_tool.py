from crewai.tools import tool
from app.database.connection import SessionLocal
from app.tools.order_lookup import lookup_order


@tool("lookup_customer_order")
def lookup_customer_order(order_number: str) -> str:
    """Look up customer order details by order number."""
    with SessionLocal() as session:
        order = lookup_order(order_number, session)
        if order is None:
            return f"No order found with order number: {order_number}"

        return str(order)
