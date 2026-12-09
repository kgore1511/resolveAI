from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.database.connection import SessionLocal
from app.database.models import Order, Ticket


def create_ticket_for_order(
    order_number: str, subject: str, description: str
) -> str:
    with SessionLocal() as session:
        order = session.scalar(
            select(Order)
            .options(joinedload(Order.customer))
            .where(Order.order_number == order_number)
        )
        if order is None:
            raise LookupError(
                f"Cannot create a ticket: order {order_number} was not found."
            )

        ticket_number = f"TKT-{uuid4().hex[:12].upper()}"
        ticket = Ticket(
            ticket_number=ticket_number,
            customer_id=order.customer_id,
            order_id=order.order_id,
            subject=subject,
            description=description,
        )
        session.add(ticket)
        session.commit()

    return ticket_number
