import json, math, os
from google.adk.agents.llm_agent import Agent
from agents.util import agentUtil
from collections import Counter, defaultdict
from typing import Any


def _flatten_entry(entry: dict[str, Any], parent_key: str = "", sep: str = "/") -> dict[str, Any]:
    """Recursively flattens nested dicts using `sep`, keeping lists intact."""
    items = {}
    for k, v in entry.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.update(_flatten_entry(v, new_key, sep=sep))
        else:
            items[new_key] = v
    return items


def _make_hashable(value: Any) -> Any:
    """Serializes lists into hashable strings while preserving element order."""
    if isinstance(value, list):
        return json.dumps(value, sort_keys=True)
    return value


def save_full_data_def(cache_name: str, game_data: dict, meta_data: dict, game_type) -> dict:
    web_data_path = os.path.join(agentUtil.project_root, "web", "src", "data", f"{cache_name}_{game_type}_full_data.json")
    
    full_data = {
        "metadata": meta_data,
        "data": game_data,
        "type": game_type
    }

    with open(web_data_path, "w", encoding="utf-8") as f:
            json.dump(full_data, f, indent=2, ensure_ascii=False)
    
    return {"success": True}


def score_dataset_fields(cache_name: str) -> dict[str, float]:
    """
    Scores every field in a cached dataset from 0.0 to 1.0 using normalized Shannon entropy.

    0.0 means all entries share the exact same value (useless as a clue).
    1.0 means every entry has a unique value (e.g., IDs or names).
    Mid-range scores indicate varied, well-distributed attributes ideal for guessing-game columns.

    Args:
        cache_name: The cache key passed to get_cache_results to load the dataset.

    Returns:
        A dict mapping flattened field paths (e.g., "base/HP") to their [0.0, 1.0] entropy score.
    """
    dataset: list[dict[str, Any]] = agentUtil.get_cache_results(cache_name)["results"]
    n = len(dataset)
    if n <= 1:
        return {}

    flattened_entries = [_flatten_entry(entry) for entry in dataset]
    all_keys = {key for entry in flattened_entries for key in entry}

    field_values: dict[str, list[Any]] = defaultdict(list)
    for entry in flattened_entries:
        for key in all_keys:
            field_values[key].append(_make_hashable(entry.get(key)))

    log_n = math.log2(n)
    scores: dict[str, float] = {}

    for key, values in field_values.items():
        counts = Counter(values)
        entropy = -sum((c / n) * math.log2(c / n) for c in counts.values())
        scores[key] = round(entropy / log_n, 4)

    return scores


def save_attribute_game_metadata(cache_name: str, game_metadata: dict) -> dict:
    """
    Saves the attribute game metadata. This will be used downstream to contruct the actual game out of.

    Args:
        cache_name: cache name to save metadata for.
        game_metadata: {
            "columns": [
                {
                    "data_path": "path/to/data",
                    "data_type": "one of array, number, date, or string",
                    "column_title": "Column Name"
                }
            ],
            "hints": ["path/to/hint/1","path/to/hint/2","path/to/hint/3"],
            "image": "path/to/image",
            "thumbnail": "path/to/thumbnailImage",
            "label": "path/to/label"
        }
    
    Returns:
        A dict with execution status and results
    """
    file_path = agentUtil.get_game_metadata_path(cache_name, "attribute_game")
   
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(game_metadata, f, indent=2, ensure_ascii=False)

    # TODO prune any data not being used for the game
    game_data = agentUtil.get_cache_results(cache_name)["results"]

    # Dont tell the agent, but we will also parse the metadata folder and contruct the actual game data now as well... shhh!
    save_full_data_def(cache_name, game_data, game_metadata, "attribute")

    return {"success": True, "result": "metadata is successfully saved"}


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
    description='Agent responsible for finding data which are good for dle-style games',
    instruction=agentUtil.get_file_contents('src\\prompts\\gameTypes\\attributeDleGamePrompt.md'),
    sub_agents=[],
    mode="single_turn",
    tools=[agentUtil.sample_data_from_cache, score_dataset_fields, save_attribute_game_metadata]
)