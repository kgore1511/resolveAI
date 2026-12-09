from crewai import LLM
from app.core.config import settings


def get_agent_llm():
    return LLM(
        model=settings.llm_model,
        api_key=settings.get_llm_api_key(),
        temperature=0.2,
    )
