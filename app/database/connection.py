from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.tools.order_lookup import lookup_order

from app.core.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=2,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_db_session():
    with SessionLocal() as session:
        yield session


def check_database():
    from sqlalchemy import text

    with engine.connect() as connection:
        return connection.execute(text("SELECT version();")).scalar_one()


if __name__ == "__main__":
    with SessionLocal() as session:
        print(lookup_order("ORD-1001", session))
