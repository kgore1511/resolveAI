from typing import TypedDict


class ResolveAIState(TypedDict, total=False):
    customer_question: str
    order_number: str

    intent: str
    needs_knowledge: bool
    needs_order_lookup: bool

    policy_context: str
    order_details: str
    order_found: bool

    resolution: str
    final_response: str

    awaiting_order_number: bool
    requires_human_intervention: bool
    escalation_reason: str
    ticket_approved: bool
    ticket_number: str

    # Human approval fields
    requires_approval: bool
    approval_status: str
    approval_reason: str
