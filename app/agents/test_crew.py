from app.agents.crew import create_support_crew


def main():
    crew = create_support_crew()

    result = crew.kickoff(
        inputs={
            "customer_question": (
                "I purchased a laptop and want to know "
                "the company's refund policy. How many days "
                "do I have to request a refund?"
            ),
            "order_number": "",
        }
    )

    print("\n========== RESOLVEAI FINAL RESPONSE ==========")
    print(result.raw)


if __name__ == "__main__":
    main()
