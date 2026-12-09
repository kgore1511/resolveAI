from app.rag.retriever import policy_retriever

questions = [
    "My laptop is marked delivered but I never received it.",
    "How many days do I have to request a refund?",
    "My headphones arrived damaged. What should I do?",
]

for question in questions:
    print("\nQUESTION:", question)
    print(policy_retriever(question))
