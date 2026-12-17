from google.adk.agents.llm_agent import Agent
from agents.gameAgents import dataDiscoveryAgents, gameDataAgent
from agents.util import agentUtil


root_agent = Agent(
    model='gemini-3.5-flash',
    name='root_agent',
    description='Orchestrator agent',
    instruction=agentUtil.get_file_contents('src\\prompts\\orchestratorPrompt.md'),
    sub_agents=[dataDiscoveryAgents.data_discovery_agent, gameDataAgent.game_data_agent]
)
