from qdrant_client import QdrantClient
from app.core.config import settings
from app.database.connection import check_database


def check_neon():
    try:
        version = check_database()
        print(f"Neon database version: {version}")
    except Exception as e:
        print(f"Failed to connect to Neon database: {e}")


def check_qdrant():
    try:
        client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
        )
        version_info = client.get_collections()
        print(f"Qdrant collections: {version_info}")
    except Exception as e:
        print(f"Failed to connect to Qdrant: {e}")


if __name__ == "__main__":
    check_neon()
    check_qdrant()
