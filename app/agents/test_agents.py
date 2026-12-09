from app.agents.roles.support_agents import create_knowledge_agent, create_order_agent
from app.agents.roles.resolution_agent import create_resolution_agent
from app.agents.roles.quality_agent import create_quality_agent


def main():
    knowledge_agent = create_knowledge_agent()
    order_agent = create_order_agent()
    resolution_agent = create_resolution_agent()
    quality_agent = create_quality_agent()

    # Example usage of the knowledge agent
    print("\nKnowledge Agent Response:")
    print(knowledge_agent.role)

    # Example usage of the order agent

    print("\nOrder Agent Response:")
    print(order_agent.role)

    print("\nResolution Agent Response:")
    print(resolution_agent.role)

    print("\nQuality Agent Response:")
    print(quality_agent.role)


if __name__ == "__main__":
    main()
