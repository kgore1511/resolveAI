import re

import litellm

from app.core.config import settings

ORDER_NUMBER_PATTERN = re.compile(r"\bORD-\d+\b", re.IGNORECASE)


def is_simple_greeting(question: str) -> bool:
    normalized_question = " ".join(
        re.sub(r"[^a-z0-9\s]", "", question.casefold()).split()
    )
    return normalized_question in {
        "hi",
        "hi there",
        "hello",
        "hello there",
        "hey",
        "hey there",
        "good morning",
        "good afternoon",
        "good evening",
        "howdy",
    }


def is_general_policy_question(question: str) -> bool:
    normalized_question = " ".join(question.casefold().split())
    policy_cues = (
        "policy",
        "policies",
        "rules",
        "how do returns work",
        "return process",
        "refund process",
        "warranty",
    )
    order_specific_cues = (
        "my order",
        "my purchase",
        "my product",
        "my item",
        "this order",
        "this purchase",
        "this product",
        "am i eligible",
        "is my ",
        "order number",
        "ord-",
    )
    return any(cue in normalized_question for cue in policy_cues) and not any(
        cue in normalized_question for cue in order_specific_cues
    )


def deterministic_order_intent(question: str) -> tuple[str, str] | None:
    normalized_question = " ".join(question.casefold().split())
    order_number_match = ORDER_NUMBER_PATTERN.search(question)
    order_reference_cues = (
        "my order",
        "this order",
        "my purchase",
        "my delivery",
        "my shipment",
        "my package",
        "my parcel",
        "order status",
        "track my order",
        "tracking for my",
        "where is my",
        "where's my",
        "when will my",
        "status of my",
        "order number",
        "am i eligible",
    )
    if not order_number_match and not any(
        cue in normalized_question for cue in order_reference_cues
    ):
        return None

    issue_cues = (
        "damaged",
        "damage",
        "defective",
        "defect",
        "broken",
        "not received",
        "never received",
        "never arrived",
        "missing",
        "refund",
        "return",
        "eligible",
        "eligibility",
        "problem",
        "issue",
        "investigate",
    )
    intent = (
        "BOTH" if any(cue in normalized_question for cue in issue_cues) else "ORDER"
    )
    order_number = order_number_match.group(0) if order_number_match else ""
    return intent, order_number


def route_customer_query(question: str, order_number: str = "") -> dict:
    if is_simple_greeting(question):
        return {
            "intent": "GREETING",
            "needs_knowledge": False,
            "needs_order_lookup": False,
            "order_number": order_number,
        }

    if is_general_policy_question(question):
        return {
            "intent": "INFORMATION",
            "needs_knowledge": True,
            "needs_order_lookup": False,
            "order_number": order_number,
        }

    deterministic_route = deterministic_order_intent(question)
    if deterministic_route:
        intent, extracted_order_number = deterministic_route
        return {
            "intent": intent,
            "needs_knowledge": intent == "BOTH",
            "needs_order_lookup": True,
            "order_number": order_number or extracted_order_number,
        }

    api_key = (
        settings.groq_api_key
        if settings.llm_provider == "groq"
        else settings.gemini_api_key
    )

    response = litellm.completion(
        model=settings.llm_model,
        api_key=api_key,
        messages=[
            {
                "role": "system",
                "content": """
                Classify the customer query into exactly one category:

                INFORMATION: General policy, refund rules, return rules,
                warranty or company information.

                ORDER: Specific order status, tracking or order details.
                Use ORDER when the customer asks for information about an
                existing order, not just general policy.

                BOTH: Order-related problems that also require policy
                verification, such as missing delivery, damaged products
                return or refund eligibility for a specific purchase, or
                refund requests concerning a specific purchase.

                A general question about return/refund rules is INFORMATION.
                Do not classify general policy questions as order-specific
                eligibility checks.

                Reply with only INFORMATION, ORDER or BOTH.
                """,
            },
            {"role": "user", "content": question},
        ],
        temperature=0,
        max_tokens=5,
    )

    intent = response.choices[0].message.content.strip().upper()

    if intent not in ["INFORMATION", "ORDER", "BOTH"]:
        intent = "INFORMATION"

    return {
        "intent": intent,
        "needs_knowledge": intent in ["INFORMATION", "BOTH"],
        "needs_order_lookup": intent in ["ORDER", "BOTH"],
        "order_number": order_number,
    }
