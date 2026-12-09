from langchain_qdrant import QdrantVectorStore, RetrievalMode
from qdrant_client import QdrantClient

from app.core.config import settings
from app.rag.embeddings import get_embeddings

COLLECTION_NAME = "resolveai_policies"


def get_qdrant_client() -> QdrantClient:
    """
    Returns a QdrantClient object for interacting with the Qdrant vector database.
    """
    return QdrantClient(
        url=settings.qdrant_url, api_key=settings.qdrant_api_key, timeout=30
    )


def get_vector_store() -> QdrantVectorStore:
    """
    Returns a QdrantVectorStore object for storing and retrieving embeddings.
    """
    qdrant_client = get_qdrant_client()
    embeddings = get_embeddings()

    return QdrantVectorStore(
        client=qdrant_client,
        collection_name=COLLECTION_NAME,
        embedding=embeddings,
        retrieval_mode=RetrievalMode.DENSE,
    )
