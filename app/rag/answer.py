from app.core.llm import generate_response
from app.rag.retriever import policy_retriever


def get_answer(question: str) -> str:
    """
    Generates an answer to the given question using the retriever and LLM.

    Args:
        question (str): The question to answer.

    Returns:
        str: The answer to the question.
    """
    retriever = policy_retriever
    llm = generate_response

    documents = retriever(question, k=3)

    if not documents:
        return "I couldn't find a relevant policy. Could you clarify your question?"

    # 2. Build context from retrieved documents
    context = "\n\n".join(
        f"Source: {doc.metadata.get('source', 'Unknown')}\n{doc.page_content}"
        for doc in documents
    )

    # 3. Create prompt
    prompt = f"""
    You are a customer support assistant for ABC Electronics.

    Answer the customer's question using ONLY the company policy context below.

    Rules:
    - Do not invent company policies.
    - Do not promise refunds or replacements without approval.
    - If the policy does not contain enough information, say that human support is required.
    - Answer only what the customer asked, using relevant policy facts only.
    - Keep the response to at most 3 short sentences and 60 words.
    - Do not add greetings, sign-offs, headings, bullets, placeholders or contact details.
    - Do not ask for an order number unless checking that customer's order or eligibility requires it.
    - Do not suggest or claim a ticket will be created; ticket creation requires separate approval.

    COMPANY POLICY:
    {context}

    CUSTOMER QUESTION:
    {question}

    Return only the concise customer-facing answer.
    """

    answer = llm(
        context,
        prompt,
        system_message="You are ResolveAI, a reliable customer support assistant.",
    )

    return answer


if __name__ == "__main__":
    question = "My laptop is marked delivered but I never received it."

    print("\nCUSTOMER QUESTION:")
    print(question)

    print("\nRESOLVEAI ANSWER:")
    print(get_answer(question))
