from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.workflows.nodes import (
    classify_node,
    greeting_node,
    knowledge_node,
    order_node,
    request_order_number_node,
    resolution_quality_node,
    ticket_node,
)
from app.workflows.state import ResolveAIState


def route_after_classification(state: ResolveAIState):
    if state["intent"] == "GREETING":
        return "greeting"

    if state.get("needs_order_lookup") and not state.get("order_number"):
        return "order_number_required"

    if state["intent"] == "INFORMATION":
        return "knowledge"

    if state["intent"] == "ORDER":
        return "order"

    return "knowledge"  # BOTH


def route_after_order(state: ResolveAIState):
    if not state.get("order_found"):
        return "order_number_required"
    return "resolution"


def route_after_order_number(state: ResolveAIState):
    if state["intent"] == "BOTH":
        return "knowledge"
    return "order"


def route_after_knowledge(state: ResolveAIState):
    if state["intent"] == "BOTH":
        return "order"

    return "resolution"


def build_resolveai_graph():

    workflow = StateGraph(ResolveAIState)

    workflow.add_node("classify", classify_node)
    workflow.add_node("greeting", greeting_node)
    workflow.add_node("order_number_required", request_order_number_node)
    workflow.add_node("knowledge", knowledge_node)
    workflow.add_node("order", order_node)
    workflow.add_node("resolution", resolution_quality_node)
    workflow.add_node("ticket", ticket_node)

    workflow.add_edge(START, "classify")

    workflow.add_conditional_edges(
        "classify",
        route_after_classification,
        {
            "greeting": "greeting",
            "order_number_required": "order_number_required",
            "knowledge": "knowledge",
            "order": "order",
        },
    )
    workflow.add_edge("greeting", END)
    workflow.add_conditional_edges(
        "order_number_required",
        route_after_order_number,
        {
            "knowledge": "knowledge",
            "order": "order",
        },
    )

    workflow.add_conditional_edges(
        "knowledge",
        route_after_knowledge,
        {
            "order": "order",
            "resolution": "resolution",
        },
    )

    workflow.add_conditional_edges(
        "order",
        route_after_order,
        {
            "order_number_required": "order_number_required",
            "resolution": "resolution",
        },
    )
    workflow.add_edge("resolution", "ticket")
    workflow.add_edge("ticket", END)

    return workflow.compile(checkpointer=InMemorySaver())


resolveai_graph = build_resolveai_graph()
