from crewai import Crew, Process, Task

from app.agents.roles.quality_agent import create_quality_agent
from app.agents.roles.resolution_agent import create_resolution_agent
from app.agents.roles.support_agents import (
    create_knowledge_agent,
    create_order_agent,
)

CUSTOMER_RESPONSE_GUIDELINES = """
Customer response requirements:
- Answer only what the customer asked, using relevant policy facts only.
- Keep the response to at most 3 short sentences and 60 words.
- Do not add greetings, sign-offs, headings, bullets, placeholders or contact details.
- Do not ask for an order number unless checking that customer's order or eligibility
  requires it.
- Do not suggest or claim a ticket will be created; ticket consent is handled
  separately by the workflow.
"""


def create_resolution_quality_tasks(
    resolution_agent,
    quality_agent,
    context_tasks=None,
):
    """Shared Resolution and Quality tasks."""

    resolution_task = Task(
        description=f"""
        Resolve the customer's support issue.

        Customer question:
        {{customer_question}}

        Company policies:
        {{policy_context}}

        Verified order details:
        {{order_details}}

        Recommend the appropriate resolution.
        Use only verified information.
        Never promise an unapproved refund.

        {CUSTOMER_RESPONSE_GUIDELINES}
        """,
        expected_output=(
            "A concise, factual resolution that directly answers the customer's "
            "question."
        ),
        agent=resolution_agent,
        context=context_tasks or [],
    )

    quality_task = Task(
        description=f"""
        Review the proposed resolution.

        Check factual accuracy and company policy compliance.
        Correct unsupported claims and refund promises.

        Apply these customer response requirements:
        {CUSTOMER_RESPONSE_GUIDELINES}

        Return only the final customer-facing response.
        """,
        expected_output=(
            "A verified, policy-compliant response of at most 3 short sentences "
            "and 60 words."
        ),
        agent=quality_agent,
        context=[resolution_task],
    )

    return resolution_task, quality_task


# Used by LangGraph
def run_resolution_quality_crew(
    customer_question: str,
    policy_context: str,
    order_details: str,
):
    resolution_agent = create_resolution_agent()
    quality_agent = create_quality_agent()

    resolution_task, quality_task = create_resolution_quality_tasks(
        resolution_agent,
        quality_agent,
    )

    crew = Crew(
        agents=[resolution_agent, quality_agent],
        tasks=[resolution_task, quality_task],
        process=Process.sequential,
        verbose=True,
    )

    return crew.kickoff(
        inputs={
            "customer_question": customer_question,
            "policy_context": policy_context,
            "order_details": order_details,
        }
    )


# Original standalone four-agent CrewAI workflow
def create_support_crew():

    knowledge_agent = create_knowledge_agent()
    order_agent = create_order_agent()
    resolution_agent = create_resolution_agent()
    quality_agent = create_quality_agent()

    knowledge_task = Task(
        description="""
        Retrieve relevant company policies for this customer question:

        {customer_question}
        """,
        expected_output="Relevant policy information with source names.",
        agent=knowledge_agent,
    )

    order_task = Task(
        description="""
        Investigate the customer's order.

        Customer question: {customer_question}
        Order number: {order_number}

        Use the order lookup tool when an order number is provided.
        Do not invent order information.
        """,
        expected_output="Verified order details or an explanation if unavailable.",
        agent=order_agent,
    )

    resolution_task, quality_task = create_resolution_quality_tasks(
        resolution_agent,
        quality_agent,
        context_tasks=[knowledge_task, order_task],
    )

    return Crew(
        agents=[
            knowledge_agent,
            order_agent,
            resolution_agent,
            quality_agent,
        ],
        tasks=[
            knowledge_task,
            order_task,
            resolution_task,
            quality_task,
        ],
        process=Process.sequential,
        verbose=True,
    )
