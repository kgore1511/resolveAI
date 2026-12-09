from uuid import uuid4

from langgraph.types import Command

from app.workflows.graph import resolveai_graph


def main():
    config = {"configurable": {"thread_id": str(uuid4())}}
    result = resolveai_graph.invoke(
        {
            "customer_question": ("what is return policy for your products?"),
            "order_number": "",
        },
        config=config,
    )

    while result.get("__interrupt__"):
        prompt = result["__interrupt__"][0].value
        order_number = input(f"{prompt['message']}\nOrder number: ").strip()
        result = resolveai_graph.invoke(Command(resume=order_number), config=config)

    print("\n========== ROUTING ==========")
    print("Intent:", result["intent"])

    print("\n========== ORDER DETAILS ==========")
    print(result.get("order_details"))

    print("\n========== FINAL RESPONSE ==========")
    print(result["final_response"])


if __name__ == "__main__":
    main()
