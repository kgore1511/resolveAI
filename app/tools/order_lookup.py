from sqlalchemy import select
from sqlalchemy.orm import joinedload, Session
from app.database.models import Order


def lookup_order(order_number: str, session: Session) -> dict[str, object] | None:
    statement = (
        select(Order)
        .options(joinedload(Order.customer))
        .where(Order.order_number == order_number)
    )

    order = session.scalar(statement)

    if order is None:
        return None

    return {
        "order_number": order.order_number,
        "product_name": order.product_name,
        "amount": str(order.amount),
        "order_status": order.order_status,
        "payment_status": order.payment_status,
        "ordered_at": order.ordered_at.isoformat() if order.ordered_at else None,
        "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
        "customer": {
            "name": order.customer.name,
            "email": order.customer.email,
        },
    }
