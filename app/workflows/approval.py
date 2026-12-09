from langgraph import interrupt


def human_approval_node(state: dict) -> dict:
    """
    This node checks if the resolution requires human approval.
    If it does, it interrupts the workflow and waits for human input.
    """
    decision = interrupt(
        {
            "type": "refund_approval",
            "message": "Human approval is required before processing a refund.",
            "order_number": state.get("order_number"),
            "proposed_resolution": state.get("resolution"),
        }
    )

    approved = decision.get("approved", False)

    return {
        "approval_status": "approved" if approved else "rejected",
        "approval_reason": decision.get("reason", ""),
    }
