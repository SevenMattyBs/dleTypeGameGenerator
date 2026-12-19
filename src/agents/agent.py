from google.adk.agents.llm_agent import Agent
from agents.gameAgents import gameTypeAgents
from agents.gameAgents import dataDiscoveryAgents
from agents.util import agentUtil

# TODO - remaining:
# 1. game type agents
#   a. game agent with prompt
#   b. game type metadata definition
#   c. game construction post-script
#   d. UI layout for game
# 2. UI decorator agent (NTH)
#   a. provided the UI layout - provide specialized styling based on the topic
#       i. fonts, icons, spacings, coloration, background image, etc.
#   b. UI layout needs to be made in a way that is extensible for this

# Main orchestrator and root agent
root_agent = Agent(
    model='gemini-3.5-flash',
    name='root_agent',
    description='Orchestrator agent',
    instruction=agentUtil.get_file_contents('src\\prompts\\orchestratorPrompt.md'),
    sub_agents=[dataDiscoveryAgents.data_discovery_agent, gameTypeAgents.attribute_guessing_game_agent]
)
