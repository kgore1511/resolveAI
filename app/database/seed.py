from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.database.connection import SessionLocal
from app.database.models import Customer, Order, Ticket


def seed_database():
    with SessionLocal() as session:
        # Customers
        customers_data = [
            ("Rahul Sharma", "rahul@example.com", "9000000001"),
            ("Priya Verma", "priya@example.com", "9000000002"),
            ("Amit Patel", "amit@example.com", "9000000003"),
        ]

        for name, email, phone in customers_data:
            existing = session.scalar(select(Customer).where(Customer.email == email))

            if not existing:
                session.add(Customer(name=name, email=email, phone=phone))

        session.flush()

        # Orders
        orders_data = [
            (
                "ORD-1001",
                "rahul@example.com",
                "Laptop Pro 14",
                "65000",
                "delivered",
                "paid",
                3,
            ),
            (
                "ORD-1002",
                "priya@example.com",
                "Wireless Headphones",
                "4500",
                "delivered",
                "paid",
                5,
            ),
            (
                "ORD-1003",
                "amit@example.com",
                "Smartphone X",
                "32000",
                "shipped",
                "paid",
                None,
            ),
            (
                "ORD-1004",
                "rahul@example.com",
                "USB-C Hub",
                "2500",
                "processing",
                "paid",
                None,
            ),
        ]

        for (
            order_number,
            email,
            product,
            amount,
            status,
            payment,
            days_ago,
        ) in orders_data:

            existing = session.scalar(
                select(Order).where(Order.order_number == order_number)
            )

            if existing:
                continue

            customer = session.scalar(select(Customer).where(Customer.email == email))

            order = Order(
                order_number=order_number,
                customer=customer,
                product_name=product,
                amount=Decimal(amount),
                order_status=status,
                payment_status=payment,
                delivered_at=(
                    date.today() - timedelta(days=days_ago)
                    if days_ago is not None
                    else None
                ),
            )

            session.add(order)

        session.flush()

        # Support tickets
        tickets_data = [
            (
                "TKT-5001",
                "rahul@example.com",
                "ORD-1001",
                "Laptop not received",
                "Customer says the laptop order is marked delivered "
                "but was not received.",
            ),
            (
                "TKT-5002",
                "priya@example.com",
                "ORD-1002",
                "Product information",
                "Customer wants information about the warranty.",
            ),
        ]

        for number, email, order_number, subject, description in tickets_data:
            existing = session.scalar(
                select(Ticket).where(Ticket.ticket_number == number)
            )

            if existing:
                continue

            customer = session.scalar(select(Customer).where(Customer.email == email))

            order = session.scalar(
                select(Order).where(Order.order_number == order_number)
            )

            session.add(
                Ticket(
                    ticket_number=number,
                    customer=customer,
                    order=order,
                    subject=subject,
                    description=description,
                )
            )

        session.commit()

    print("Synthetic data seeded successfully!")


if __name__ == "__main__":
    seed_database()
