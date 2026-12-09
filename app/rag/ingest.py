from langchain_qdrant import QdrantVectorStore

from app.core.config import settings
from app.rag.embeddings import get_embeddings
from app.rag.loader import load_and_split_document
from app.rag.vectore_store import get_qdrant_client, COLLECTION_NAME


def ingest_documents():
    client = get_qdrant_client()

    if client.collection_exists(collection_name=COLLECTION_NAME):
        client.delete_collection(collection_name=COLLECTION_NAME)

    documents = load_and_split_document()
    QdrantVectorStore.from_documents(
        documents,
        embedding=get_embeddings(),
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
        timeout=30,
        collection_name=COLLECTION_NAME,
    )

    print(
        f"Successfully ingested {len(documents)} documents into Qdrant collection '{COLLECTION_NAME}'."
    )


if __name__ == "__main__":
    ingest_documents()
