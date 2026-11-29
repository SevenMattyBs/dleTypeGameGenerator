from google.adk.agents.llm_agent import Agent
from src.agents import dataDiscoveryAgents

root_agent = Agent(
    model='gemini-3.5-flash',
    name='root_agent',
    description='Orchestrator agent',
    instruction='Your job is to delegate work to your data discovery tools based on the user request.',
    sub_agents=[dataDiscoveryAgents.data_discovery_agent]
)
