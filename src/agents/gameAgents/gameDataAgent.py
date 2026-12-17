import os, json, httpx, logging
from google.adk.agents.llm_agent import Agent
from google.adk.tools.agent_tool import AgentTool
from src.agents.util import agentUtil


game_data_agent = Agent(
    name='game_data_agent',
    model='gemini-3.6-flash',
    description='Agent repsonsible for grooming existing data into usable game data.',
    instruction=agentUtil.get_file_contents('src\\prompts\\dataDiscoveryPrompt.md'),
    sub_agents=[],
    mode="single_turn",
    tools=[]
)