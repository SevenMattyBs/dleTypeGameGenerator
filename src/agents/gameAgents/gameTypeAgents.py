import os, json, httpx, logging
from google.adk.agents.llm_agent import Agent
from google.adk.tools.agent_tool import AgentTool
from src.agents.util import agentUtil



def save_game_metadata(cache_name: str, game_type: str, game_metadata: dict) -> dict:

    file_path = agentUtil.get_game_metadata_path(cache_name, game_type)

    return {"success": True, "result": "metadata is successfully saved"}
    

def save_attribute_game_metadata(cache_name: str, game_metadata: dict) -> dict:

    # TODO - fill out this game metadata from the parameters of this function call
    # and provide it to the agent.
    # Function of cached data -> game metadat
    # ? post process function of the agent which programmatically creates the actual game data

    game_metadata = {
        "columns": {
            "attribute_column": {
                "data_path": "path_to_data",
                "data_type": ""
            }
        },
        "hints": ["path.to.hint.1",],
        "title": "title"
    }

    return save_game_metadata(cache_name, "attribute_game", game_metadata)


game_data_agent = Agent(
    name='game_data_agent',
    model='gemini-3.6-flash',
    description='Agent repsonsible for grooming existing data into usable game data.',
    instruction=agentUtil.get_file_contents('src\\prompts\\dataGamificationPrompt.md'),
    sub_agents=[],
    mode="single_turn",
    tools=[]
)

"""
notes to self:
Thinking we can give it access to the first entry like with the review agent. Then require it to provide a list of
paths to the attributes it wants to use, probably 6-10 attributes. 

"""
attribute_guessing_game_agent = Agent(
    name='attribute_guessing_game_agent',
    model='gemini-3.6-flash',
    description='Agent responsible for finding data which are good for dle style games',
    instruction=agentUtil.get_file_contents('src\\prompts\\attributeDleGamePrompt.md'),
    sub_agents=[],
    mode="single_turn",
    tools=[agentUtil.sample_data_from_cache, save_attribute_game_metadata]
)