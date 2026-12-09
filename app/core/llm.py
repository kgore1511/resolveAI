import litellm

from app.core.config import settings


def generate_response(
    context: str,
    question: str,
    system_message: str = "you are helpful customer support AI.",
    max_tokens: int | None = None,
) -> str:

    completion_options = {
        "model": settings.llm_model,
        "api_key": settings.get_llm_api_key(),
        "messages": [
            {"role": "system", "content": system_message},
            {"role": "user", "content": f"Context: {context}\n\nQuestion: {question}"},
        ],
    }
    if max_tokens is not None:
        completion_options["max_tokens"] = max_tokens

    response = litellm.completion(
        **completion_options,
    )
    return response.choices[0].message.content


if __name__ == "__main__":
    test_context = "You are a helpful assistant."
    test_prompt = "Hello, I need help with my order."
    response = generate_response(test_context, test_prompt)
    print("AI Response:", response)
