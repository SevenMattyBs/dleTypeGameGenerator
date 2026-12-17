import duckdb, os
from typing import Any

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


def get_cache_results(cache_name: str, limit: int) -> dict[str, Any]:
    """Query and return the first row of data from the specified DuckDB cache.

    Args:
        cache_name: Index for the data.

    Returns:
        dictionary containing the first result row or an error message
    """
    db_path = get_db_path(cache_name)

    with duckdb.connect(db_path) as con:
        result = con.execute(f"SELECT * FROM {cache_name} LIMIT {limit}").fetchdf()
    if result is None or result.empty:
        return {
            "success": False,
            "error": f"Failed to find any data in cache with name {cache_name}, create and load data into cache with cache_data operation.",
        }
    return {"success": True, "result": result.to_dict(orient="records")}


def get_db_path(cache_name: str) -> str:
    """
     Creates file cache dir and returns absolute path to the db file.
    """
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    cache_dir = os.path.join(project_root, "resultCache")
    os.makedirs(cache_dir, exist_ok=True)

    file_name = cache_name if cache_name.endswith(".json") else f"{cache_name}.json"
    return os.path.join(cache_dir, file_name)
