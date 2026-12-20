import duckdb, os, json, re, html
from typing import Any
from pympler import asizeof

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

def get_file_contents(file_ref):
    with open(file_ref, "r", encoding="utf-8") as file:
        return file.read()


def get_cache_schema(cache_name: str) -> dict:
    """After cache has data, but before it can be queried, use this tool to detect cache schema to query against.

    Args:
        cache_name: Index for the data.

    Returns:
        dictionary containing schema information
    """
    db_path = get_db_path(cache_name)

    with duckdb.connect(db_path) as con:
        schema = con.execute(f"DESCRIBE {cache_name}").fetchdf()
    if schema is None:
        return {"success": False, "error": f"Failed to find cache with name {cache_name}, create and load data into cache with cache_data operation."}
    return {"success": True, "schema": schema.to_dict(orient="records")}


def get_cache_results(cache_name: str) -> dict:
    """Read and return the first item from the specified cache file.

    Args:
        cache_name: Index for the data.

    Returns:
        dictionary containing the first result row or an error message
    """
    db_path = get_db_path(cache_name)

    try:
        with open(db_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {
            "success": False,
            "error": f"Failed to find cache with name {cache_name}, create and load data into cache with cache_data operation.",
        }

    if not data:
        return {
            "success": False,
            "error": f"Cache {cache_name} is empty.",
        }

    return {"success": True, "results": data}


# Truncate to limit and remove fields which have too much data
def truncate_data_response(response_data, truncate_length=-1) -> dict | list:

    if isinstance(response_data, list):
        size = len(response_data)
        if isinstance(response_data[0], str):
            response_data = [f"originalLength - {size}"]
        else:
            response_data = [truncate_data_response(response_data[0], truncate_length)]
            response_data.append({"originalLength": size})
    
    elif isinstance(response_data, dict):
        for key, value in response_data.items():
            if isinstance(value, (list, dict)):
                response_data[key] = truncate_data_response(value, truncate_length)
            else:
                size = asizeof.asizeof(value)
                if not isinstance(value, str) or len(value) < len(f"TRUNCATED - original: {size}"):
                    continue
                else:
                    if truncate_length != -1:
                        response_data[key] = f"Result too long, TRUNCATED to {truncate_length} bytes - {value[:truncate_length]}"
                    else:
                        response_data[key] = f"TRUNCATED - original: {size}B"

    return response_data


def sample_data_from_cache(cache_name: str):
    """Sample the result of the cache. Any results longer than 300 chars are truncated.

    Args:
        cache_name: Index for the data.

    Returns:
        dictionary containing if the operation succeeded and other metadata.
    """
    result = get_cache_results(cache_name)
    if result["success"] is False:
        return result

    records = result.get("results")
    if isinstance(records, list) and len(records) > 0:
        first_result = records[0]
    else:
        first_result = records
    return truncate_data_response(first_result, 300)


def get_db_path(cache_name: str) -> str:
    """
     Creates file cache dir and returns absolute path to the db file.
    """
    cache_dir = os.path.join(project_root, "resultCache")
    os.makedirs(cache_dir, exist_ok=True)

    file_name = cache_name if cache_name.endswith(".json") else f"{cache_name}.json"
    return os.path.join(cache_dir, file_name)


def get_game_metadata_path(cache_name: str, metadata_file_name: str) -> str:
    """
     Creates file cache dir and returns absolute path to the db file.
    """    
    cache_dir = os.path.join(project_root, "gameMetadata")
    os.makedirs(cache_dir, exist_ok=True)
    cache_metadata_dir = os.path.join(cache_dir, f"{cache_name}_game_metadata")
    os.makedirs(cache_metadata_dir, exist_ok=True)

    file_name = metadata_file_name if metadata_file_name.endswith(".json") else f"{metadata_file_name}.json"
    return os.path.join(cache_metadata_dir, file_name)


def clean_html(raw: str) -> str:
    """Strip citation superscripts, replace <br> with commas, and drop remaining HTML."""
    if not raw:
        return ""
    text = re.sub(r"<sup[^>]*>.*?</sup>", "", raw, flags=re.S)
    text = re.sub(r"<br\s*/?>", ", ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip(" ,")