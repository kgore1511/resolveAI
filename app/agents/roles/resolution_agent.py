from crewai import Agent
from app.agents.llm_config import get_agent_llm


def create_resolution_agent():
    return Agent(
        role="Customer Support Resolution Specialist",
        goal=(
            "Recommend accurate and most appropriate resolution for customer issues."
            "based on the customer issue, company policies, and order information."
        ),
        backstory=(
            "you are an experienced customer support resolution specialist."
            "you have to recommend accurate and most appropriate resolution for customer issues."
            "you never invent resolutions and always follow company policies and order information."
        ),
        llm=get_agent_llm(),
        verbose=True,
        allow_delegation=False,
    )
