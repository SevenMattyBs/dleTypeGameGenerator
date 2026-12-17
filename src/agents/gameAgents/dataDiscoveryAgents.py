import os, json, httpx, logging
from typing import Any, Optional
from google.adk.agents.llm_agent import Agent
from google.adk.tools.tool_context import ToolContext
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool
from firecrawl import Firecrawl
from pympler import asizeof
import numpy as np
from src.agents.util import agentUtil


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


# Truncate to limit and remove fields which have too much data
def truncate_data_response(response_data, truncate_length=-1) -> dict | list:
    if isinstance(response_data, np.ndarray):
        response_data = response_data.tolist()

    if isinstance(response_data, list):
        size = len(response_data)
        if isinstance(response_data[0], str):
            response_data = [f"originalLength - {size}"]
        else:
            response_data = [truncate_data_response(response_data[0], truncate_length)]
            response_data.append({"originalLength": size})
    elif isinstance(response_data, dict):
        for key, value in response_data.items():
            if isinstance(value, (list, dict, np.ndarray)):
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


def call_rest_api(url: str, method: str = "GET", headers_json: Optional[str] = None, query_params_json: Optional[str] = None,
    body_json: Optional[str] = None) -> dict:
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

        # logging.debug(f"call_rest_api: full response: {response_data}")

        # compress response to not blow up context if called from AI
        if truncate_response:

            # AI shouldnt care about the actual values themselves so long as it has access to the template
            # and the ammount of data that is available
            response_data = truncate_data_response(response_data)
            return {
                "status_code": response.status_code,
                "ok": response.is_success,
                "data": response_data,
                "truncated": True,
                "metadata": f"Result is trunctated to 1 responses per list. Original size per list is listed as an element in list. Use this as a guide for caching the remaining data."
            }

        return {
            "status_code": response.status_code,
            "ok": response.is_success,
            "data": response_data,
        }
    except Exception as e:
        return {"status_code": None, "ok": False, "error": str(e)}


def sample_data_from_cache(cache_name: str):
    """Sample the result of the cache. Any results longer than 300 chars are truncated.

    Args:
        cache_name: Index for the data.

    Returns:
        dictionary containing if the operation succeeded and other metadata.
    """
    result = agentUtil.get_cache_results(cache_name, 1)
    if result["success"] is False:
        return result

    return truncate_data_response(result, 300)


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
        file_path = agentUtil.get_db_path(cache_name)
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


# print(get_cache_schema("test_pokemon"))
# print(call_rest_api("https://dattebayo-api.onrender.com/characters?page=1&limit=5", "GET"))
# print(truncate_data_response(json.loads('[{"_score":133.05072,"id":16568,"api_model":"artworks","api_link":"https://api.artic.edu/api/v1/artworks/16568","is_boosted":true,"title":"Water Lilies","thumbnail":{"lqip":"data:image/gif;base64,R0lGODlhBQAFAPQAAEZcaFFfdVtqbk9ldFBlcVFocllrcFlrd11rdl9sdFZtf15wcWV0d2R2eGByfmd6eGl6e2t9elZxiGF4kWB4kmJ9kGJ8lWeCkWSAnQAAAAAAAAAAAAAAAAAAAAAAAAAAACH5BAAAAAAALAAAAAAFAAUAAAUVoJBADXI4TLRMWHU9hmRRCjAURBACADs=","width":8808,"height":8460,"alt_text":"Painting of a pond seen up close spotted with thickly painted pink and white water lilies and a shadow across the top third of the picture."},"timestamp":"2026-12-13T23:27:38-06:00"},{"_score":123.271935,"id":16571,"api_model":"artworks","api_link":"https://api.artic.edu/api/v1/artworks/16571","is_boosted":true,"title":"Arrival of the Normandy Train, Gare Saint-Lazare","thumbnail":{"lqip":"data:image/gif;base64,R0lGODlhBwAFAPUAADU8QkROS0ZPU0hSVk1YXVFWUlBXXlFaWVNcWFFkV1plVVtjWmBnWmFqXmRrX05ZYFFaYlljbF5qbGNsY2ZydmlzdWRxeGdze2l1fWx3fG16enJ4fH+KioWOkZeam5yjqZ2lqrG1ubS6vwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACH5BAAAAAAALAAAAAAHAAUAAAYhQIKmYslQDoONp8ORBECi0OfyKEAMmAhAgFhMHA2GIhEEADs=","width":6786,"height":5092,"alt_text":"Loosely painted image of an open-air train station. On the right, a parked train gives off an enormous plumb of white smoke, making the scene look as though it were full of clouds. A huddled mass of barely discernible people crowd around the train on both sides of the tracks. Blue, green, and gray tones dominate."},"timestamp":"2026-12-14T03:31:26-06:00"}]')))
# 1. Dedicated sub-agent that ONLY uses google_search - Restriction from ADK, cannot provide google_search built in tool directly
# no idea why...

google_search_agent = Agent(
    name="google_search_agent",
    model="gemini-3.5-flash",
    description="Searches Google for live web facts, URLs, and documentation. Search the web to discover relevant wikis, data tables, or API docs. Should be called first",
    instruction="Answer queries using Google Search and include source context.",
    tools=[google_search],
)

verify_result_agent = Agent(
    name="verify_result_agent",
    model="gemini-3.5-flash",
    description="Verifies the results of the cache, and instructs if the data found is within acceptable scope.",
    instruction=agentUtil.get_file_contents('src\\prompts\\dataDiscoveryReviewPrompt.md'),
    tools=[sample_data_from_cache],
)

data_discovery_agent = Agent(
    name='data_discovery_agent',
    model='gemini-3.6-flash',
    description='Agent responsible for scraping the internet and discovering the data sources for the requested information.',
    instruction=agentUtil.get_file_contents('src\\prompts\\dataDiscoveryPrompt.md'),
    sub_agents=[],
    mode="single_turn",
    tools=[AgentTool(agent=google_search_agent), AgentTool(agent=verify_result_agent), call_rest_api, cache_data]
)