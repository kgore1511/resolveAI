from types import SimpleNamespace
from uuid import uuid4

from langgraph.types import Command
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import main as cli
from app.agents import crew as support_crew
from app.database.base import Base
from app.database.models import Customer, Order, Ticket
from app.tools import ticket_creation
from app.workflows import nodes, router
from app.workflows.graph import resolveai_graph


def test_graph_pauses_for_order_number_before_lookup(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "route_customer_query",
        lambda **kwargs: {
            "intent": "ORDER",
            "needs_knowledge": False,
            "needs_order_lookup": True,
            "order_number": "",
        },
    )
    monkeypatch.setattr(nodes, "SessionLocal", lambda: _SessionContext())
    monkeypatch.setattr(nodes, "lookup_order", lambda order_number, session: {"ok": True})
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: SimpleNamespace(raw="Your order is on its way."),
    )
    config = {"configurable": {"thread_id": str(uuid4())}}

    result = resolveai_graph.invoke(
        {"customer_question": "Where is my order?", "order_number": ""},
        config=config,
    )

    assert result["__interrupt__"][0].value["type"] == "order_number"
    assert "order number" in result["__interrupt__"][0].value["message"].lower()
    assert "check the order status" in result["__interrupt__"][0].value[
        "message"
    ].lower()

    blank_response = resolveai_graph.invoke(
        Command(resume=""), config=config
    )
    assert "valid order number" in blank_response["__interrupt__"][0].value[
        "message"
    ].lower()

    resumed = resolveai_graph.invoke(Command(resume="ORD-1001"), config=config)

    assert resumed["order_number"] == "ORD-1001"
    assert resumed["final_response"] == "Your order is on its way."


def test_eligibility_question_gets_relevant_order_number_prompt(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "route_customer_query",
        lambda **kwargs: {
            "intent": "BOTH",
            "needs_knowledge": True,
            "needs_order_lookup": True,
            "order_number": "",
        },
    )
    result = resolveai_graph.invoke(
        {
            "customer_question": "Am I eligible to return this product?",
            "order_number": "",
        },
        config={"configurable": {"thread_id": str(uuid4())}},
    )

    prompt = result["__interrupt__"][0].value
    assert prompt["type"] == "order_number"
    assert "return or refund eligibility" in prompt["message"].lower()


def test_order_intent_requires_order_lookup_without_order_number(monkeypatch):
    monkeypatch.setattr(
        router.litellm,
        "completion",
        lambda **kwargs: SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="ORDER"))]
        ),
    )

    result = router.route_customer_query("Where is my order?")

    assert result["needs_order_lookup"] is True
    assert result["order_number"] == ""


def test_order_status_question_uses_database_route_and_extracts_order_number(
    monkeypatch,
):
    monkeypatch.setattr(
        router.litellm,
        "completion",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("A clear order status query should skip classification.")
        ),
    )
    database_lookups = []

    def lookup_order(order_number, session):
        database_lookups.append(order_number)
        return {
            "order_number": order_number,
            "order_status": "shipped",
        }

    monkeypatch.setattr(nodes, "SessionLocal", lambda: _SessionContext())
    monkeypatch.setattr(nodes, "lookup_order", lookup_order)
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: SimpleNamespace(raw="Your order has shipped."),
    )

    result = resolveai_graph.invoke(
        {
            "customer_question": "Can you check order ORD-1001 status?",
            "order_number": "",
        },
        config={"configurable": {"thread_id": str(uuid4())}},
    )

    assert result["intent"] == "ORDER"
    assert result["order_number"] == "ORD-1001"
    assert "shipped" in result["order_details"]
    assert database_lookups == ["ORD-1001"]


def test_personal_delivery_issue_uses_order_and_policy_routes():
    result = router.route_customer_query(
        "My order was delivered but never arrived.",
    )

    assert result["intent"] == "BOTH"
    assert result["needs_knowledge"] is True
    assert result["needs_order_lookup"] is True


def test_greeting_skips_classifier_retrieval_and_crewai(monkeypatch):
    monkeypatch.setattr(
        router.litellm,
        "completion",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("A greeting should skip intent classification.")
        ),
    )
    direct_calls = []

    def direct_response(**kwargs):
        direct_calls.append(kwargs)
        return "Hi! How can I help you today?"

    monkeypatch.setattr(nodes, "generate_response", direct_response)
    monkeypatch.setattr(
        nodes,
        "policy_retriever",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("A greeting should skip policy retrieval.")
        ),
    )
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("A greeting should skip CrewAI.")
        ),
    )

    result = resolveai_graph.invoke(
        {
            "customer_question": "hi!",
            "order_number": "",
        },
        config={"configurable": {"thread_id": str(uuid4())}},
    )

    assert result["intent"] == "GREETING"
    assert result["final_response"] == "Hi! How can I help you today?"
    assert "__interrupt__" not in result
    assert len(direct_calls) == 1
    assert direct_calls[0]["max_tokens"] == 40


def test_general_return_policy_does_not_request_order_number(monkeypatch):
    monkeypatch.setattr(
        router.litellm,
        "completion",
        lambda **kwargs: SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="BOTH"))]
        ),
    )

    result = router.route_customer_query(
        "what is return policy for your products?"
    )

    assert result["intent"] == "INFORMATION"
    assert result["needs_knowledge"] is True
    assert result["needs_order_lookup"] is False


def test_purchase_specific_return_eligibility_still_checks_order(monkeypatch):
    monkeypatch.setattr(
        router.litellm,
        "completion",
        lambda **kwargs: SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="BOTH"))]
        ),
    )

    result = router.route_customer_query("Am I eligible to return this product?")

    assert result["intent"] == "BOTH"
    assert result["needs_order_lookup"] is True


def test_general_policy_query_completes_graph_without_order_prompt(monkeypatch):
    monkeypatch.setattr(
        router.litellm,
        "completion",
        lambda **kwargs: SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="BOTH"))]
        ),
    )
    monkeypatch.setattr(nodes, "policy_retriever", lambda question, k: [])
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: SimpleNamespace(
            raw="The return policy allows eligible products to be returned."
        ),
    )

    result = resolveai_graph.invoke(
        {
            "customer_question": "what is return policy for your products?",
            "order_number": "",
        },
        config={"configurable": {"thread_id": str(uuid4())}},
    )

    assert result["intent"] == "INFORMATION"
    assert "__interrupt__" not in result
    assert result.get("order_details", "") == ""
    assert "return policy" in result["final_response"].lower()


def test_customer_response_task_requires_a_concise_direct_answer(monkeypatch):
    task_arguments = []

    def fake_task(**kwargs):
        task_arguments.append(kwargs)
        return SimpleNamespace(**kwargs)

    monkeypatch.setattr(support_crew, "Task", fake_task)
    support_crew.create_resolution_quality_tasks(object(), object())

    assert len(task_arguments) == 2
    assert "{customer_question}" in task_arguments[0]["description"]
    assert "{policy_context}" in task_arguments[0]["description"]
    assert "{order_details}" in task_arguments[0]["description"]
    for task in task_arguments:
        assert "at most 3 short sentences and 60 words" in task["description"]
        assert "Do not add greetings, sign-offs" in task["description"]
        assert "Do not ask for an order number unless" in task["description"]
        assert "Do not suggest or claim a ticket" in task["description"]


def test_graph_asks_before_creating_a_human_support_ticket(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "route_customer_query",
        lambda **kwargs: {
            "intent": "INFORMATION",
            "needs_knowledge": False,
            "needs_order_lookup": False,
            "order_number": "",
        },
    )
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: SimpleNamespace(
            raw="A human support specialist needs to review this case."
        ),
    )
    created_tickets = []
    monkeypatch.setattr(
        nodes,
        "create_ticket_for_order",
        lambda **kwargs: created_tickets.append(kwargs) or "TKT-RESUMED",
    )
    config = {"configurable": {"thread_id": str(uuid4())}}

    result = resolveai_graph.invoke(
        {
            "customer_question": "I need to speak to a human agent.",
            "order_number": "",
        },
        config=config,
    )

    assert result["__interrupt__"][0].value["type"] == "ticket_approval"
    assert created_tickets == []

    order_prompt = resolveai_graph.invoke(Command(resume="yes"), config=config)
    assert order_prompt["__interrupt__"][0].value["type"] == "order_number"

    resumed = resolveai_graph.invoke(Command(resume="ORD-1001"), config=config)
    assert resumed["ticket_number"] == "TKT-RESUMED"
    assert resumed["order_number"] == "ORD-1001"
    assert "TKT-RESUMED" in resumed["final_response"]
    assert created_tickets[0]["order_number"] == "ORD-1001"


def test_declining_ticket_does_not_create_one(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "route_customer_query",
        lambda **kwargs: {
            "intent": "INFORMATION",
            "needs_knowledge": False,
            "needs_order_lookup": False,
            "order_number": "",
        },
    )
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: SimpleNamespace(raw="A human agent should review this."),
    )
    created_tickets = []
    monkeypatch.setattr(
        nodes,
        "create_ticket_for_order",
        lambda **kwargs: created_tickets.append(kwargs),
    )
    config = {"configurable": {"thread_id": str(uuid4())}}

    pending = resolveai_graph.invoke(
        {
            "customer_question": "I need to speak to a human agent.",
            "order_number": "",
        },
        config=config,
    )
    result = resolveai_graph.invoke(Command(resume="no"), config=config)

    assert pending["__interrupt__"][0].value["type"] == "ticket_approval"
    assert result["requires_human_intervention"] is True
    assert result["ticket_approved"] is False
    assert result["ticket_number"] == ""
    assert "No support ticket was created." in result["final_response"]
    assert created_tickets == []


def test_graph_creates_ticket_after_customer_confirmation(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "route_customer_query",
        lambda **kwargs: {
            "intent": "ORDER",
            "needs_knowledge": False,
            "needs_order_lookup": True,
            "order_number": "ORD-1001",
        },
    )
    monkeypatch.setattr(nodes, "SessionLocal", lambda: _SessionContext())
    monkeypatch.setattr(nodes, "lookup_order", lambda order_number, session: {"ok": True})
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: SimpleNamespace(
            raw="A human support specialist needs to review this case."
        ),
    )
    created_tickets = []

    def create_ticket(order_number, subject, description):
        created_tickets.append((order_number, subject, description))
        return "TKT-TEST"

    monkeypatch.setattr(nodes, "create_ticket_for_order", create_ticket)
    config = {"configurable": {"thread_id": str(uuid4())}}

    result = resolveai_graph.invoke(
        {
            "customer_question": "My delivered order was never received.",
            "order_number": "ORD-1001",
        },
        config=config,
    )

    assert result["__interrupt__"][0].value["type"] == "ticket_approval"
    result = resolveai_graph.invoke(Command(resume="yes"), config=config)

    assert result["requires_human_intervention"] is True
    assert result["ticket_number"] == "TKT-TEST"
    assert "TKT-TEST" in result["final_response"]
    assert created_tickets[0][0] == "ORD-1001"


def test_cli_reasks_with_order_number_and_prints_ticket_result(monkeypatch, capsys):
    results = iter(
        [
            {
                "__interrupt__": (
                    SimpleNamespace(
                        value={
                            "type": "ticket_approval",
                            "message": "Would you like me to create a ticket?",
                        }
                    ),
                ),
            },
            {
                "__interrupt__": (
                    SimpleNamespace(
                        value={
                            "type": "order_number",
                            "message": "Please share your order number.",
                        }
                    ),
                ),
            },
            {"final_response": "Support ticket TKT-TEST created."},
        ]
    )
    invocations = []

    class _Graph:
        def invoke(self, input, config):
            invocations.append((input, config))
            return next(results)

    prompts = iter(["My delivered order never arrived.", "yes", "ORD-1001"])
    monkeypatch.setattr(cli, "resolveai_graph", _Graph())
    monkeypatch.setattr("builtins.input", lambda prompt: next(prompts))

    cli.main()

    assert invocations[0][0] == {
        "customer_question": "My delivered order never arrived.",
        "order_number": "",
    }
    assert invocations[1][0].resume == "yes"
    assert invocations[2][0].resume == "ORD-1001"
    assert invocations[0][1] == invocations[1][1] == invocations[2][1]
    assert "Support ticket TKT-TEST created." in capsys.readouterr().out


def test_ticket_reasons_are_specific_to_human_intervention():
    assert nodes.support_ticket_reason("My delivered order never arrived.")
    assert nodes.support_ticket_reason("Please process a refund for my order.")
    assert nodes.support_ticket_reason("I need to speak to a human agent.")
    assert nodes.support_ticket_reason("I received a damaged product.")
    assert nodes.support_ticket_reason("What is your refund policy?") is None
    assert nodes.support_ticket_reason("How do I request a refund?") is None
    assert nodes.support_ticket_reason("What is the damaged product policy?") is None


def test_ticket_approval_accepts_natural_yes_and_no_responses():
    assert nodes.ticket_approval_decision("y") is True
    assert nodes.ticket_approval_decision("Yes, please") is True
    assert nodes.ticket_approval_decision("Go ahead and create it") is True
    assert nodes.ticket_approval_decision("n") is False
    assert nodes.ticket_approval_decision("No thanks") is False
    assert nodes.ticket_approval_decision("not now") is False
    assert nodes.ticket_approval_decision("maybe") is None


def test_information_answer_does_not_trigger_ticket_prompt(monkeypatch):
    monkeypatch.setattr(
        nodes,
        "route_customer_query",
        lambda **kwargs: {
            "intent": "INFORMATION",
            "needs_knowledge": False,
            "needs_order_lookup": False,
            "order_number": "",
        },
    )
    monkeypatch.setattr(
        nodes,
        "run_resolution_quality_crew",
        lambda **kwargs: SimpleNamespace(
            raw=(
                "You may return unused products within 7 days. "
                "Contact support if you have more questions."
            )
        ),
    )

    result = resolveai_graph.invoke(
        {
            "customer_question": "What is your return policy?",
            "order_number": "",
        },
        config={"configurable": {"thread_id": str(uuid4())}},
    )

    assert "__interrupt__" not in result
    assert result.get("ticket_number", "") == ""
    assert "return unused products" in result["final_response"]


def test_ticket_is_created_for_the_customer_order(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    test_sessions = sessionmaker(bind=engine, expire_on_commit=False)

    with test_sessions() as session:
        customer = Customer(name="Test Customer", email="test@example.com")
        order = Order(
            customer=customer,
            order_number="ORD-TEST-1",
            product_name="Test product",
            amount=10,
            order_status="delivered",
            payment_status="paid",
        )
        session.add(order)
        session.commit()
        customer_id = customer.customer_id
        order_id = order.order_id

    monkeypatch.setattr(ticket_creation, "SessionLocal", test_sessions)
    ticket_number = ticket_creation.create_ticket_for_order(
        "ORD-TEST-1", "Product damaged", "Customer reported damage."
    )

    with test_sessions() as session:
        ticket = session.scalar(
            select(Ticket).where(Ticket.ticket_number == ticket_number)
        )
        assert ticket is not None
        assert ticket.customer_id == customer_id
        assert ticket.order_id == order_id

    engine.dispose()


class _SessionContext:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False
