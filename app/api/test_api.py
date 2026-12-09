from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from langgraph.types import Command

from app.api.main import app
from app.workflows import nodes


class _FakeGraph:
    def __init__(self):
        self.values = {}
        self.interrupts = ()

    def invoke(self, graph_input, config):
        if isinstance(graph_input, dict):
            self.thread_id = config["configurable"]["thread_id"]
            self.values = {
                **graph_input,
                "intent": "ORDER",
            }
            prompt = (
                {
                    "type": "ticket_approval",
                    "message": "Would you like me to create a support ticket?",
                }
                if "human" in graph_input["customer_question"].casefold()
                else {
                    "type": "order_number",
                    "message": "Please share your order number.",
                }
            )
            self.interrupts = (
                SimpleNamespace(value=prompt),
            )
            return {
                **self.values,
                "__interrupt__": self.interrupts,
            }

        assert isinstance(graph_input, Command)
        if self.interrupts[0].value["type"] == "ticket_approval":
            self.interrupts = (
                SimpleNamespace(
                    value={
                        "type": "order_number",
                        "message": "Please share your order number.",
                    }
                ),
            )
            return {**self.values, "__interrupt__": self.interrupts}

        self.values = {
            **self.values,
            "final_response": "Your order is on its way.",
            "requires_human_intervention": True,
            "ticket_number": "TKT-API",
        }
        self.interrupts = ()
        return self.values

    def get_state(self, config):
        if self.values and config["configurable"]["thread_id"] == self.thread_id:
            return SimpleNamespace(values=self.values, interrupts=self.interrupts)
        return SimpleNamespace(values={}, interrupts=())

    @property
    def thread_id(self):
        return self._thread_id

    @thread_id.setter
    def thread_id(self, value):
        self._thread_id = value


def test_create_and_resume_conversation():
    graph = _FakeGraph()
    original_graph = app.state.graph
    app.state.graph = graph
    client = TestClient(app)
    try:
        started = client.post(
            "/api/v1/conversations",
            json={"question": "Where is my order?"},
        )

        assert started.status_code == 201
        pending = started.json()
        assert pending["status"] == "awaiting_input"
        assert pending["required_input"] == "order_number"
        assert pending["reply"] == "Please share your order number."

        current = client.get(
            f"/api/v1/conversations/{pending['conversation_id']}"
        )
        assert current.status_code == 200
        assert current.json()["required_input"] == "order_number"

        resumed = client.post(
            f"/api/v1/conversations/{pending['conversation_id']}/messages",
            json={"message": "ORD-1001"},
        )
        assert resumed.status_code == 200
        assert resumed.json()["status"] == "completed"
        assert resumed.json()["reply"] == "Your order is on its way."
    finally:
        app.state.graph = original_graph


def test_reply_rejects_unknown_or_completed_conversation():
    graph = _FakeGraph()
    original_graph = app.state.graph
    app.state.graph = graph
    client = TestClient(app)
    try:
        unknown_id = uuid4()
        unknown = client.post(
            f"/api/v1/conversations/{unknown_id}/messages",
            json={"message": "ORD-1001"},
        )
        assert unknown.status_code == 404

        started = client.post(
            "/api/v1/conversations",
            json={"question": "Where is my order?"},
        )
        conversation_id = started.json()["conversation_id"]
        client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"message": "ORD-1001"},
        )
        completed_reply = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"message": "another message"},
        )
        assert completed_reply.status_code == 409
    finally:
        app.state.graph = original_graph


def test_empty_question_is_rejected():
    client = TestClient(app)
    response = client.post(
        "/api/v1/conversations",
        json={"question": "   "},
    )

    assert response.status_code == 422


def test_greeting_with_empty_llm_response_returns_a_reply(monkeypatch):
    monkeypatch.setattr(nodes, "generate_response", lambda **kwargs: None)

    response = TestClient(app).post(
        "/api/v1/conversations",
        json={"question": "hi"},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "completed"
    assert response.json()["reply"] == "Hi! How can I help you today?"


def test_api_resumes_ticket_confirmation_then_order_number():
    graph = _FakeGraph()
    original_graph = app.state.graph
    app.state.graph = graph
    client = TestClient(app)
    try:
        started = client.post(
            "/api/v1/conversations",
            json={"question": "I need to speak to a human agent."},
        )
        conversation_id = started.json()["conversation_id"]
        assert started.json()["required_input"] == "ticket_approval"

        approval = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"message": "yes"},
        )
        assert approval.status_code == 200
        assert approval.json()["required_input"] == "order_number"

        completed = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"message": "ORD-1001"},
        )
        assert completed.status_code == 200
        assert completed.json()["status"] == "completed"
        assert completed.json()["ticket_number"] == "TKT-API"
    finally:
        app.state.graph = original_graph
