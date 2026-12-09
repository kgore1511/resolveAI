from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, status
from langgraph.types import Command

from app.api.schemas import (
    ConversationCreate,
    ConversationReply,
    ConversationResponse,
)
from app.workflows.graph import resolveai_graph

app = FastAPI(
    title="ResolveAI Support API",
    description=(
        "Customer support conversations with resumable order lookups and "
        "customer-approved ticket creation."
    ),
    version="1.0.0",
)
app.state.graph = resolveai_graph


def _format_response(
    conversation_id: UUID,
    values: dict,
    interrupts: tuple = (),
) -> ConversationResponse:
    if interrupts:
        prompt = interrupts[0].value
        required_input = prompt.get("type")
        if required_input not in {"order_number", "ticket_approval"}:
            raise RuntimeError(f"Unsupported conversation input type: {required_input}")
        return ConversationResponse(
            conversation_id=conversation_id,
            status="awaiting_input",
            reply=prompt["message"],
            required_input=required_input,
            intent=values.get("intent"),
            requires_human_intervention=values.get(
                "requires_human_intervention", False
            ),
            ticket_number=values.get("ticket_number"),
        )

    final_response = values.get("final_response")
    if not final_response:
        raise RuntimeError("Completed conversation is missing its final response.")

    return ConversationResponse(
        conversation_id=conversation_id,
        status="completed",
        reply=final_response,
        intent=values.get("intent"),
        requires_human_intervention=values.get("requires_human_intervention", False),
        ticket_number=values.get("ticket_number"),
    )


def _conversation_config(conversation_id: UUID) -> dict:
    return {"configurable": {"thread_id": str(conversation_id)}}


def _get_snapshot(request: Request, conversation_id: UUID):
    graph = request.app.state.graph
    config = _conversation_config(conversation_id)
    snapshot = graph.get_state(config)
    if not snapshot.values:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return graph, config, snapshot


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/api/v1/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["conversations"],
    summary="Start a customer support conversation",
)
def create_conversation(
    payload: ConversationCreate, request: Request
) -> ConversationResponse:
    conversation_id = uuid4()
    initial_state = {
        "customer_question": payload.question,
        "order_number": payload.order_number or "",
    }
    result = request.app.state.graph.invoke(
        initial_state, config=_conversation_config(conversation_id)
    )
    return _format_response(
        conversation_id,
        result,
        tuple(result.get("__interrupt__", ())),
    )


@app.get(
    "/api/v1/conversations/{conversation_id}",
    response_model=ConversationResponse,
    tags=["conversations"],
    summary="Get conversation status",
)
def get_conversation(
    conversation_id: UUID, request: Request
) -> ConversationResponse:
    _, _, snapshot = _get_snapshot(request, conversation_id)
    return _format_response(
        conversation_id,
        snapshot.values,
        tuple(snapshot.interrupts),
    )


@app.post(
    "/api/v1/conversations/{conversation_id}/messages",
    response_model=ConversationResponse,
    tags=["conversations"],
    summary="Reply to a pending conversation prompt",
)
def reply_to_conversation(
    conversation_id: UUID,
    payload: ConversationReply,
    request: Request,
) -> ConversationResponse:
    graph, config, snapshot = _get_snapshot(request, conversation_id)
    if not snapshot.interrupts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conversation is complete and is not waiting for input.",
        )

    result = graph.invoke(Command(resume=payload.message), config=config)
    return _format_response(
        conversation_id,
        result,
        tuple(result.get("__interrupt__", ())),
    )
