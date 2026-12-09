from langgraph.types import interrupt

from app.agents.crew import run_resolution_quality_crew
from app.core.llm import generate_response
from app.database.connection import SessionLocal
from app.rag.retriever import policy_retriever
from app.tools.order_lookup import lookup_order
from app.tools.ticket_creation import create_ticket_for_order
from app.workflows.router import route_customer_query


def classify_node(state: dict) -> str:

    result = route_customer_query(
        question=state["customer_question"], order_number=state.get("order_number", "")
    )
    return result


def greeting_node(state: dict) -> dict[str, str]:
    response = generate_response(
        context="",
        question=state["customer_question"],
        system_message=(
            "You are ResolveAI, a friendly customer support assistant. "
            "Reply to a simple greeting naturally in one short sentence. "
            "Do not use tools, ask for order details, or mention tickets."
        ),
        max_tokens=40,
    )
    if not isinstance(response, str) or not response.strip():
        response = "Hi! How can I help you today?"
    return {"final_response": response}


def request_order_number_node(state: dict) -> dict[str, object]:
    question = state.get("customer_question", "").casefold()
    if any(term in question for term in ("return", "refund", "eligible", "eligibility")):
        message = (
            "I can check the order and its return or refund eligibility. "
            "Please share your order number."
        )
    elif any(term in question for term in ("status", "track", "where is", "delivery")):
        message = "I can check the order status for you. Please share your order number."
    else:
        message = (
            "I need the order number to check the details relevant to your question."
        )

    if state.get("order_found") is False:
        message = (
            f"I couldn't find order {state.get('order_number', '')}. "
            "Please check the number and enter it again."
        )

    prompt = {
        "type": "order_number",
        "message": message,
    }
    order_number = interrupt(prompt)
    while not isinstance(order_number, str) or not order_number.strip():
        order_number = interrupt(
            {
                **prompt,
                "message": "I still need a valid order number to look up the order.",
            }
        )

    return {
        "order_number": order_number.strip(),
        "awaiting_order_number": False,
    }


def knowledge_node(state: dict) -> dict[str, str]:
    if not state.get("needs_knowledge"):
        return {"policy_context": ""}

    documents = policy_retriever(state["customer_question"], k=3)

    if not documents:
        return {"policy_context": "No relevant company policy found."}

    context = "\n\n".join(
        f"Source: {doc.metadata.get('source', 'Unknown')}\n{doc.page_content}"
        for doc in documents
    )
    return {"policy_context": context}


def order_node(state: dict) -> dict:

    order_number = state.get("order_number", "")

    if not state.get("needs_order_lookup"):
        return {"order_details": ""}

    if not order_number:
        return {"order_details": "Order number is required."}

    with SessionLocal() as session:
        order = lookup_order(order_number, session)

    if not order:
        return {
            "order_details": "",
            "order_found": False,
            "final_response": (
                f"I couldn't find order {order_number}. Please check the number "
                "and send it again so I can continue."
            ),
        }

    return {"order_details": str(order), "order_found": True}


def support_ticket_reason(question: str) -> str | None:
    question_text = question.casefold()

    damage_terms = ("damaged", "damage", "defective", "defect", "broken", "broke")
    reported_damage_cues = (
        "my ",
        "i received",
        "i got",
        "arrived",
        "product is",
        "item is",
        "it is",
        "it's",
    )
    escalation_question_cues = (
        "not received",
        "never received",
        "never arrived",
        "never got",
        "didn't receive",
        "didn't get",
        "did not receive",
        "did not get",
        "missing delivery",
        "previous resolution",
        "earlier resolution",
        "previous answer",
        "still unresolved",
        "not resolved",
        "still have the same issue",
    )
    refund_action_cues = (
        "i want a refund",
        "i'd like a refund",
        "i would like a refund",
        "i need a refund",
        "can i get a refund",
        "could i get a refund",
        "please refund",
        "refund my",
        "my refund",
        "process a refund",
        "process my refund",
        "issue a refund",
        "requesting a refund",
    )
    reported_damage = any(term in question_text for term in damage_terms) and any(
        cue in question_text for cue in reported_damage_cues
    )
    if reported_damage:
        return "Damaged or defective products need human inspection."
    if any(cue in question_text for cue in escalation_question_cues):
        return "A delivery or unresolved-order issue needs human investigation."
    if any(cue in question_text for cue in refund_action_cues):
        return "A human agent must review refund requests before processing."
    if any(
        phrase in question_text
        for phrase in (
            "speak to a human",
            "talk to a human",
            "human agent",
            "real person",
            "please investigate",
            "needs investigation",
            "needs to be investigated",
        )
    ):
        return "This issue needs human review or investigation."
    return None


def ticket_approval_decision(answer: str) -> bool | None:
    normalized = answer.strip().casefold()
    affirmative_prefixes = (
        "yes",
        "yep",
        "yeah",
        "sure",
        "okay",
        "ok",
        "absolutely",
        "go ahead",
        "please do",
        "create a ticket",
        "open a ticket",
    )
    if normalized == "y" or normalized.startswith(affirmative_prefixes):
        return True
    if normalized == "n" or normalized.startswith(
        ("no", "nope", "nah", "not now", "don't", "do not")
    ):
        return False
    return None


def resolution_quality_node(state: dict) -> dict:

    result = run_resolution_quality_crew(
        customer_question=state["customer_question"],
        policy_context=state.get("policy_context", ""),
        order_details=state.get("order_details", ""),
    )

    return {
        "resolution": str(result),
        "final_response": result.raw,
    }


def ticket_node(state: dict) -> dict[str, object]:
    question = state["customer_question"]
    response = state.get("final_response", "")
    escalation_reason = support_ticket_reason(question)
    if not escalation_reason:
        return {"requires_human_intervention": False, "ticket_number": ""}

    decision = interrupt(
        {
            "type": "ticket_approval",
            "message": (
                f"{escalation_reason} Would you like me to create a support ticket? "
                "Please answer yes or no."
            ),
        }
    )
    approved = (
        ticket_approval_decision(decision) if isinstance(decision, str) else None
    )
    while approved is None:
        decision = interrupt(
            {
                "type": "ticket_approval",
                "message": "Please answer yes or no. Would you like me to create a ticket?",
            }
        )
        approved = (
            ticket_approval_decision(decision) if isinstance(decision, str) else None
        )

    if not approved:
        return {
            "requires_human_intervention": True,
            "escalation_reason": escalation_reason,
            "ticket_approved": False,
            "ticket_number": "",
            "final_response": f"{response}\n\nNo support ticket was created.",
        }

    order_number = state.get("order_number", "")
    while True:
        if not order_number:
            order_number = interrupt(
                {
                    "type": "order_number",
                    "message": (
                        "Please share your order number so I can link the support "
                        "ticket to the correct order."
                    ),
                }
            )
        if not isinstance(order_number, str) or not order_number.strip():
            order_number = ""
            continue

        order_number = order_number.strip()
        try:
            ticket_number = create_ticket_for_order(
                order_number=order_number,
                subject=f"Human support requested: {question}"[:200],
                description=question,
            )
        except LookupError:
            order_number = interrupt(
                {
                    "type": "order_number",
                    "message": (
                        "I couldn't find that order number to link to the ticket. "
                        "Please check it and send the order number again."
                    ),
                }
            )
            continue
        break

    return {
        "order_number": order_number,
        "awaiting_order_number": False,
        "requires_human_intervention": True,
        "escalation_reason": escalation_reason,
        "ticket_approved": True,
        "ticket_number": ticket_number,
        "final_response": (
            f"{response}\n\nI've created support ticket {ticket_number} for a "
            "human support specialist to review."
        ),
    }
