from crewai import Agent
from app.agents.llm_config import get_agent_llm
from app.agents.tools.knowledge_tool import search_company_policies
from app.agents.tools.order_tool import lookup_customer_order


def create_knowledge_agent():
    return Agent(
        role="Customer Support Knowledge Specialist",
        goal="Find accurate company policy for customer issue",
        backstory=(
            "you are an experienced support policy specialist."
            "you have to retrieve relevant policies and never invent company rules"
        ),
        tools=[search_company_policies],
        llm=get_agent_llm(),
        verbose=True,
        allow_delegation=False,
    )


def create_order_agent():
    return Agent(
        role="Customer Order Investigation Specialist",
        goal="Retrieve accurate order information for customer database",
        backstory=(
            "you investigate the customers orders using the customer order lookup tool."
            "you never assume an order status and invent order information bu own."
        ),
        tools=[lookup_customer_order],
        llm=get_agent_llm(),
        verbose=True,
        allow_delegation=False,
    )
