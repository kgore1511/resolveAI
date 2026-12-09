from app.rag.vectore_store import get_vector_store


def get_policy_retriever():
    """
    Returns a retriever for the policy documents stored in the Qdrant vector database.
    """
    vector_store = get_vector_store()
    return vector_store.as_retriever(search_type="similarity", search_kwargs={"k": 4})


def policy_retriever(question: str, k: int = 3):
    retriever = get_policy_retriever()
    documents = retriever.invoke(question, k=k)

    return documents
