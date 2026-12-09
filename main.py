from uuid import uuid4

from langgraph.types import Command

from app.workflows.graph import resolveai_graph


def main():
    question = input("What can I help you with? ").strip()
    if not question:
        print("Please enter a question.")
        return

    config = {"configurable": {"thread_id": str(uuid4())}}
    result = resolveai_graph.invoke(
        {"customer_question": question, "order_number": ""}, config=config
    )
    while result.get("__interrupt__"):
        prompt = result["__interrupt__"][0].value
        prompt_hint = {
            "order_number": "Order number",
            "ticket_approval": "Your choice",
        }.get(prompt["type"], "Your response")
        answer = input(f"{prompt['message']}\n{prompt_hint}: ").strip()
        result = resolveai_graph.invoke(Command(resume=answer), config=config)

    print(result["final_response"])


if __name__ == "__main__":
    main()
