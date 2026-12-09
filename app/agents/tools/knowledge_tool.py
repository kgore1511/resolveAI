from crewai.tools import tool
from app.rag.retriever import policy_retriever


@tool("search_company_policies")
def search_company_policies(question: str):
    """Search for company policies based on a question."""
    documents = policy_retriever(question, k=3)
    if not documents:
        return "No relevant company policy found"

    results = []

    for doc in documents:
        results.append(
            f"Source: {doc.metadata.get('source', 'Unknown')}\n{doc.page_content}"
        )

    return "\n\n".join(results)
