import os, json, httpx
from typing import Any, Optional
from google.adk.agents.llm_agent import Agent
from google.adk.tools.tool_context import ToolContext
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool
from firecrawl import Firecrawl
from firecrawl.types import SearchResultWeb

fc = Firecrawl(api_key=str(os.environ.get("FIRECRAWL_API_KEY")))


def discover_sources(query: str) -> dict[str, Any]:
    """Search the web to discover relevant wikis, data tables, or API docs. Should be called first.

    Args:
        query: Search query targeting a wiki, dataset, or API (e.g., "Modern Warfare 2 weapons wiki").
    """
    res = fc.search(query=query, limit=5, tool_detail="compact")
    if res.web:
        for web_result in res.web:
            if isinstance(web_result, SearchResultWeb):
                if web_result.description:
                    web_result.description = web_result.description[:1000] if len(web_result.description) > 1000 else web_result.description
                if web_result.title:
                    web_result.title = web_result.title[:1000] if len(web_result.title) > 1000 else web_result.title

    # print('Result from discover_sources with query: {}, {}', str, res)

    # with open("searchOutput.txt", "w", encoding="utf-8") as file:
    #    file.write(str(res))

    return {"results": res}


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


def read_result_cache(range: tuple[int, int], tool_context: ToolContext) -> str:
    """Read from the local file cache. Results of other tool calls will inform if this needs to be called and for which file. Needed for if results from other tool call were too large for current context.

    Args:
        range: Range of characters to read from the file.
        tool_context: Contains relevant information for pulling form cache.
    """
    return ""


def call_rest_api(url: str, method: str = "GET", headers_json: Optional[str] = None, query_params_json: Optional[str] = None,
    body_json: Optional[str] = None, timeout_seconds: int = 30) -> dict:
    """Makes a generic HTTP/REST API request to any specified URL. 
    Use this tool when you need to fetch data from an external REST API endpoint.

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
    try:
        headers = json.loads(headers_json) if headers_json else {}
        params = json.loads(query_params_json) if query_params_json else None
        json_body = json.loads(body_json) if body_json else None

        if method in ["DELETE", "POST", "PATCH"]:
            return  {"status_code": "403", "ok": False, "error": "This tool only allows for POST and GET methods"}

        with httpx.Client(timeout=timeout_seconds) as client:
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
            response_data = response.text

        return {
            "status_code": response.status_code,
            "ok": response.is_success,
            "data": response_data,
        }
    except Exception as e:
        return {"status_code": None, "ok": False, "error": str(e)}


def save_data(data_name: str, data_content: list[dict[str, Any]]) -> dict:
    """Save the queried data in a standard format for downstream reads. This method will extend any existing data
        with index data_name with the new data provided in data_content if cache already exists for it.

    Args:
        data_name: Index for the data.
        data_content: List of entries which describe the desired data which was pulled
            by upstream data discovery. Extends existing data if already exists.

    Returns:
        dictionary containing if the operation succeeded and other metadata 
    """
    if not data_content or not data_name:
        return {"success": False, "error": "both data_name and data_content are required to save data"}

    try:
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        cache_dir = os.path.join(project_root, "resultCache")
        os.makedirs(cache_dir, exist_ok=True)

        file_name = data_name if data_name.endswith(".json") else f"{data_name}.json"
        file_path = os.path.join(cache_dir, file_name)

        final_data_content = data_content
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
            "message": f"Data successfully saved to {file_name}",
            "file_name": file_name,
            "file_path": file_path,
            "entries_saved": len(data_content),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    

def get_file_contents(file_ref):
    with open(file_ref, "r", encoding="utf-8") as file:
        return file.read()

# 1. Dedicated sub-agent that ONLY uses google_search - Restriction from ADK, cannot provide google_search built in tool directly
# no idea why...
google_search_agent = Agent(
    name="google_search_agent",
    model="gemini-3.5-flash",
    description="Searches Google for live web facts, URLs, and documentation. Search the web to discover relevant wikis, data tables, or API docs. Should be called first",
    instruction="Answer queries using Google Search and include source context.",
    tools=[google_search],
)

data_discovery_agent = Agent(
    model='gemini-3.5-flash',
    name='data_discovery_agent',
    description='Agent responsible for scraping the internet and discovering the data sources for the requested information.',
    instruction=get_file_contents('src\\prompts\\dataDiscoveryPrompt.txt'),
    sub_agents=[],
    mode="single_turn",
    tools=[AgentTool(agent=google_search_agent), map_site_urls, scrape_page_data, call_rest_api, save_data]
)