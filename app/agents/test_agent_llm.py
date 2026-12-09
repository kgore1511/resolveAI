from app.agents.llm_config import get_agent_llm


def main():
    llm = get_agent_llm()

    response = llm.call(
        messages=[
            {
                "role": "user",
                "content": "Explain your role as a customer support AI in two sentences.",
            }
        ]
    )

    print("\nCREWAI LLM RESPONSE:")
    print(response)


if __name__ == "__main__":
    main()
