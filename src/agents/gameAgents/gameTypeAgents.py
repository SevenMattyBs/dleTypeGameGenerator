import json, math, os
from google.adk.agents.llm_agent import Agent
from agents.util import agentUtil
from collections import Counter, defaultdict
from typing import Any


def _flatten_entry(entry: dict[str, Any], parent_key: str = "", sep: str = "/") -> dict[str, Any]:
    """Recursively flattens nested dicts using `sep`, keeping lists intact."""
    items = {}
    if not isinstance(entry, dict):
        return items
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


def save_full_data_def(cache_name: str, game_data: list, meta_data: dict, game_type) -> dict:
    web_data_path = os.path.join(agentUtil.project_root, "web", "src", "data", f"{cache_name}_{game_type}_full_data.json")
    
    full_data = {
        "metadata": meta_data,
        "data": game_data,
        "type": game_type
    }

    with open(web_data_path, "w", encoding="utf-8") as f:
            json.dump(full_data, f, indent=2, ensure_ascii=False)
    
    return {"success": True}


def score_dataset_fields(cache_name: str) -> dict[str, dict[str, float]]:
    """
    Scores every field in a cached dataset from 0.0 to 1.0 using normalized Shannon entropy and coverage.

    0.0 entropy means all entries share the exact same value (useless as a clue).
    1.0 entropy means every entry has a unique value (e.g., IDs or names).
    Mid-range scores indicate varied, well-distributed attributes ideal for guessing-game columns.

    0.0 coverage means no record has this data (should never be 0.0 but may be very low)
    1.0 coverage means every entry contrains this attribute
    Try to include data which has the most coverage.
    
    Args:
        cache_name: The cache key passed to get_cache_results to load the dataset.

    Returns:
        A dict mapping flattened field paths (e.g., "base/HP") to their [0.0, 1.0] entropy score and
        the coverage of the attribute across the entire data [0.0, 1.0].
    """
    cache_res = agentUtil.get_cache_results(cache_name)
    if not cache_res.get("success"):
        return {}

    dataset = cache_res.get("results")
    if not isinstance(dataset, list):
        return {}

    n = len(dataset)
    if n <= 1:
        return {}

    flattened_entries = [_flatten_entry(entry) for entry in dataset if isinstance(entry, dict)]
    if not flattened_entries:
        return {}

    all_keys = {key for entry in flattened_entries for key in entry}
    scores: dict[str, dict[str, float]] = {}

    for key in all_keys:
        raw_values = [entry.get(key) for entry in flattened_entries]
        valid_values = [
            _make_hashable(v) for v in raw_values 
            if v is not None and v != "" and v != [] and v != {}
        ]

        coverage = len(valid_values) / n
        if not valid_values:
            scores[key] = {"entropy": 0.0, "coverage": round(coverage, 4)}
            continue

        counts = Counter(valid_values)
        m = len(valid_values)
        log_m = math.log2(m) if m > 1 else 1.0
        entropy = -sum((c / m) * math.log2(c / m) for c in counts.values()) / log_m if m > 1 else 0.0

        scores[key] = {
            "entropy": round(entropy, 4),
            "coverage": round(coverage, 4),
        }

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
                    "data_type": "one of array, number, date, string, or ordered_string",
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

    cache_res = agentUtil.get_cache_results(cache_name)
    game_data = cache_res.get("results", []) if cache_res.get("success") else []

    # Dont tell the agent, but we will also parse the metadata folder and contruct the actual game data now as well... shhh!
    if not isinstance(game_data, list):
        game_data = [game_data]

    # prune data not used or useful (low coverage) for the game
    final_game_data = []
    column_tolerance = 1 # if the entry is missing more than N of the columns, prune it

    for entry in game_data:
        missing_columns = 0
        flatten_entry = _flatten_entry(entry)
        for column in game_metadata.get("columns", []):
            data_path = column.get("data_path", "")
            if column.get("data_type") == "array":
                data_path = data_path.rsplit("/", 1)[0] # truncate index, just see if list exists

            if data_path not in flatten_entry:
                missing_columns += 1
            # not of bool will just give the boolean value, and empty list can still be proper data so we will not count against it.
            elif not isinstance(flatten_entry.get(data_path), (bool, list)) and not flatten_entry.get(data_path):
                missing_columns += 1

        if missing_columns <= column_tolerance:
            final_game_data.append(flatten_entry)
    
    save_full_data_def(cache_name, final_game_data, game_metadata, "attribute")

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