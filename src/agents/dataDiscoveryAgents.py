import os, json, httpx, duckdb, logging
from typing import Any, Optional
from google.adk.agents.llm_agent import Agent
from google.adk.tools.tool_context import ToolContext
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool
from firecrawl import Firecrawl
from pympler import asizeof

fc = Firecrawl(api_key=str(os.environ.get("FIRECRAWL_API_KEY")))

def map_site_urls(base_url: str, keyword: str) -> dict[str, Any]:
    """Map a website to find specific sub-pages matching a keyword. Use for drilling down into information in a website.

    Args:
        base_url: The root domain discovered (e.g., "https://callofduty.fandom.com").
        keyword: Filter term for URLs (e.g., "Modern_Warfare_II").
    """
    res = fc.map(url=base_url, search=keyword, limit=15)
    return {"urls": res.links if hasattr(res, "links") else res}


def scrape_page_data(url: str) -> dict[str, Any]:
    """Scrape clean main-content Markdown from a specific URL. Used to get the main content of the site to read from in markdown format.

    Args:
        url: The exact webpage URL to extract data from.
    """
    doc = fc.scrape(url, formats=["markdown"], only_main_content=True)
    # Cap length to prevent blowing up context on huge wiki tables
    print('Result from scrape_page_data with query: {}, {}', str, doc)

    # markdown = (doc.markdown or "")[:20000]
    return {"url": url, "markdown": doc}


def truncate_data_response(response_data, limit=2) -> Any:
    list_key = None
    list_response = None

    # if response is already list, truncate it, else find nested list and assume data is there
    if isinstance(response_data, list):
        list_response = response_data
    if isinstance(response_data, dict):
        for key, value in response_data.items():
            if isinstance(value, list):
                list_response = value
                list_key = key

    if list_response is None:
        return response_data, 0

    # Truncate to limit and remove fields which have too much data
    original_size = len(list_response)
    if len(list_response) > limit:
        list_response = list_response[:limit]
    for result in list_response:
        if isinstance(result, dict):
            for key, value in result.items():
                size = asizeof.asizeof(value)
                result[key] = f"TRUNCATED - original: {size}B"

    if list_key:
        response_data[list_key] = list_response
    else:
        response_data = list_response
    
    return response_data, original_size

def call_rest_api(url: str, method: str = "GET", headers_json: Optional[str] = None, query_params_json: Optional[str] = None,
    body_json: Optional[str] = None, ) -> dict:
    """Makes a generic HTTP/REST API request to any specified URL. Use this tool to fetch truncated data from an external REST API endpoint.
    Once a valid response is found, continue to caching.
    
    Args:
        url: The full target endpoint URL (e.g.,
            "https://api.example.com/v1/items").
        method: HTTP method to use, only "GET" or "POST".
        headers_json: Optional JSON string of HTTP headers (e.g., '{"Accept":
            "application/json"}').
        query_params_json: Optional JSON string of URL query parameters.
        body_json: Optional JSON string representing the request payload for POST.
        timeout_seconds: Request timeout in seconds (defaults to 30).
    
    Returns:
        A dictionary containing the HTTP status_code, response headers, and parsed
        json or text body.
    """
    return call_rest_api_unsafe(url, method, headers_json, query_params_json, body_json, True)

def call_rest_api_unsafe(url: str, method: str = "GET", headers_json: Optional[str] = None, query_params_json: Optional[str] = None,
    body_json: Optional[str] = None, truncate_response: bool = False) -> dict:
   
    try:
        headers = json.loads(headers_json) if headers_json else {}
        params = json.loads(query_params_json) if query_params_json else None
        json_body = json.loads(body_json) if body_json else None

        if method.upper() in ["DELETE", "POST", "PATCH"]:
            return  {"status_code": "403", "ok": False, "error": "This tool only allows for POST and GET methods"}

        with httpx.Client(timeout=30) as client:
            response = client.request(
                method=method.upper(),
                url=url,
                headers=headers,
                params=params,
                json=json_body,
            )

        try:
            response_data = response.json()
        except ValueError:
            try:
                response_data = json.loads(response.text)
            except ValueError:
                return {"status_code": "500", "ok": False, "error": "API did not return valid json response, look elseware."}

        logging.debug(f"call_rest_api: full response: {response_data}")

        # compress response to not blow up context if called from AI
        if truncate_response:
            limit = 2
            response_data, original_size = truncate_data_response(response_data, limit)
            if original_size > limit:
                return {
                    "status_code": response.status_code,
                    "ok": response.is_success,
                    "data": response_data,
                    "truncated": True,
                    "metadata": f"Result is trunctated to {limit} responses - original size {original_size}, use this as a guide for caching the remaining data."
                }
            else: 
                return {
                    "status_code": response.status_code,
                    "ok": response.is_success,
                    "data": response_data,
                    "metadata": "Use this as a guide for caching the remaining data."
                }

        return {
            "status_code": response.status_code,
            "ok": response.is_success,
            "data": response_data,
        }
    except Exception as e:
        return {"status_code": None, "ok": False, "error": str(e)}


def cache_data(cache_name: str, url: str, result_path: str, method: str = "GET", headers_json: Optional[str] = None, query_params_json: Optional[str] = None,
    body_json: Optional[str] = None) -> dict:
    """Save the queried data in a standard format for downstream reads. This method will extend any existing data
        with index cache_name with the new data provided in cache_content if cache already exists for it.

    Args:
        cache_name: Index for the data.
        url: The full target endpoint URL (e.g.,"https://api.example.com/v1/items").
        result_path: EX: data response = {"status": 200, "data":{"results":[...]}, result_path = "results". Path to the content to cache by periods.
            Should always include the path that drills down to the actual data, this avoids caching erroneous wrappers in the response. 
        method: HTTP method to use, only "GET" or "POST".
        headers_json: Optional JSON string of HTTP headers (e.g., '{"Accept": "application/json"}').
        query_params_json: Optional JSON string of URL query parameters.
        body_json: Optional JSON string representing the request payload for POST.

    Returns:
        dictionary containing if the operation succeeded and other metadata 
    """
    if not cache_name or not url:
        return {"success": False, "error": "both cache_name and url are required to save data"}

    try:
        file_path = get_db_path(cache_name)
        query_result = call_rest_api_unsafe(url, method, headers_json, query_params_json, body_json)
        
        # Do not want to initialize DB before we know we have data to store
        if query_result["ok"] != True:
            return query_result
        
        query_result = query_result["data"]
        if result_path and result_path != ".":
            path = result_path.split(".")
            for path_seg in path:
                if query_result[path_seg]:
                    query_result = query_result[path_seg]
                else:
                    return {"success": False, "error": f"No data found when following path - {result_path}"}

        data_count = len(query_result)
        logging.debug(f"cache_data: result length {data_count}")
        final_data_content = query_result
        if not isinstance(final_data_content, list):
            final_data_content = [final_data_content]

        try: 
            with open(file_path, "r", encoding="utf-8") as f:
                existing_data = json.load(f)
                if isinstance(existing_data, list):
                    final_data_content.extend(existing_data)
        except Exception as e:
            print(f"No existing data exists for source, creating new file: {str(e)}")
            
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(final_data_content, f, indent=2, ensure_ascii=False)

        return {
            "success": True,
            "message": f"Data successfully saved to cache {cache_name}",
            "entries_saved": data_count,
        }
    
    except Exception as e:
        logging.error(f"cache_data: error thrown {e}")
        return {"success": False, "error": str(e)}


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


def get_file_contents(file_ref):
    with open(file_ref, "r", encoding="utf-8") as file:
        return file.read()


def get_db_path(cache_name: str) -> str:
    """
     Creates file cache dir and returns absolute path to the db file.
    """
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    cache_dir = os.path.join(project_root, "resultCache")
    os.makedirs(cache_dir, exist_ok=True)

    file_name = cache_name if cache_name.endswith(".json") else f"{cache_name}.json"
    return os.path.join(cache_dir, file_name)


# 1. Dedicated sub-agent that ONLY uses google_search - Restriction from ADK, cannot provide google_search built in tool directly
# no idea why...

# print(get_cache_schema("test_pokemon"))
# print(call_rest_api("https://dattebayo-api.onrender.com/characters?page=1&limit=5", "GET"))

google_search_agent = Agent(
    name="google_search_agent",
    model="gemini-3.5-flash",
    description="Searches Google for live web facts, URLs, and documentation. Search the web to discover relevant wikis, data tables, or API docs. Should be called first",
    instruction="Answer queries using Google Search and include source context.",
    tools=[google_search],
)

data_discovery_agent = Agent(
    model='gemini-3.6-flash',
    name='data_discovery_agent',
    description='Agent responsible for scraping the internet and discovering the data sources for the requested information.',
    instruction=get_file_contents('src\\prompts\\dataDiscoveryPrompt.txt'),
    sub_agents=[],
    mode="single_turn",
    tools=[AgentTool(agent=google_search_agent), map_site_urls, scrape_page_data, call_rest_api, cache_data, get_cache_schema]
)