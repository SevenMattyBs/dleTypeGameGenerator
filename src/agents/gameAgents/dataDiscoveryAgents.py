import os, json, httpx, logging
from typing import Any, Optional
from google.adk.agents.llm_agent import Agent
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool
from agents.util import agentUtil

API_URL = os.getenv("MEDIAWIKI_API_URL", "https://en.wikipedia.org/w/api.php")
WIKI_HEADERS = {
    # MediaWiki operators expect an identifying User-Agent with contact info. Good Etiquette, and they may 403 us without it.
    "User-Agent": os.getenv("MEDIAWIKI_USER_AGENT", "DataDiscoveryAgent/0.1 (contact@example.com)")
}
MAX_RECORDS = 1000
BATCH_SIZE = 50  # Safe default for MediaWiki action=query title batches


def _cache_data(cache_name: str, cacheable_data: list) -> dict:
    """Given a list of data, cache it with the provided cache name. Any data already at that cache will be extended with
    the new data provided in this call."""

    if not isinstance(cacheable_data, list):
        cacheable_data = [cacheable_data]
    data_count = len(cacheable_data)
    logging.debug(f"cache_data: result length {data_count}")

    file_path = agentUtil.get_db_path(cache_name)

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            existing_data = json.load(f)
            if isinstance(existing_data, list):
                existing_data.extend(cacheable_data)
                cacheable_data = existing_data
    except Exception as e:
        logging.debug(f"No existing data for cache {cache_name}, creating new file: {e}")
        
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(cacheable_data, f, indent=2, ensure_ascii=False)

    return {
        "success": True,
        "message": f"Data successfully saved to cache {cache_name}",
        "cache_name": cache_name,
        "entries_saved": data_count,
        "total_cached_entries": len(cacheable_data),
    }

def _parse_fandom_infobox(raw_infoboxes: str | None) -> dict[str, str]:
    """Flatten Fandom's double-encoded pageprops.infoboxes JSON into {label: value}."""
    if not raw_infoboxes:
        return {}
    try:
        boxes = json.loads(raw_infoboxes)
    except json.JSONDecodeError:
        return {}

    fields: dict[str, str] = {}
    for box in boxes:
        for block in box.get("data", []):
            if block.get("type") != "group":
                continue
            for item in block.get("data", {}).get("value", []):
                if item.get("type") == "data":
                    d = item.get("data", {})
                    label = agentUtil.clean_html(d.get("label", ""))
                    value = agentUtil.clean_html(d.get("value", ""))
                    if label and value:
                        fields[label] = value
    return fields


def _normalize_wiki_page(page: dict) -> dict:
    pageprops = page.get("pageprops") or {}
    raw_summary = page.get("extract") or pageprops.get("fandomdescription", "")
    return {
        "pageid": page.get("pageid"),
        "title": page.get("title"),
        "ns": page.get("ns"),
        "url": page.get("fullurl"),
        "summary": raw_summary, # include full summary.
        "attributes": _parse_fandom_infobox(pageprops.get("infoboxes")),
    }


def _discover_wiki_titles(
    url: str,
    discovery_mode: str,
    discovery_query: Optional[str],
    max_records: int,
    headers: dict,
    base_params: dict,
) -> tuple[list[str], Optional[str]]:
    """Stage 1: Discover up to max_records page titles using MediaWiki list queries."""
    mode_map = {
        "search": ("search", "srsearch", "srlimit", "srcontinue"),
        "allpages": ("allpages", "apprefix", "aplimit", "apcontinue"),
        "categorymembers": ("categorymembers", "cmtitle", "cmlimit", "cmcontinue"),
        "prefixsearch": ("prefixsearch", "pssearch", "pslimit", "psoffset"),
    }
    if discovery_mode not in mode_map:
        return [], f"Unsupported discovery_mode: {discovery_mode}, consult this mode_map {mode_map}"

    list_name, query_param, limit_param, continue_param = mode_map[discovery_mode]
    titles: list[str] = []
    continuation: dict = {}

    while len(titles) < max_records:
        page_limit = min(500, max_records - len(titles))
        params = {
            **base_params,
            "action": "query",
            "list": list_name,
            limit_param: str(page_limit),
            "format": "json",
            "formatversion": "2",
            **continuation,
        }
        if discovery_query:
            params[query_param] = discovery_query

        resp = call_rest_api_unsafe(url, "GET", json.dumps(headers) if headers else None, json.dumps(params))
        if not resp.get("ok"):
            return [], resp.get("error", "Title discovery request failed")

        payload = resp.get("data") or {}
        query_block = payload.get("query") or {}

        if discovery_mode == "search":
            items = query_block.get("search") or []
            titles.extend(item["title"] for item in items if item.get("title"))
        elif discovery_mode == "allpages":
            items = query_block.get("allpages") or []
            titles.extend(item["title"] for item in items if item.get("title"))
        elif discovery_mode == "categorymembers":
            items = query_block.get("categorymembers") or []
            titles.extend(item["title"] for item in items if item.get("title"))
        elif discovery_mode == "prefixsearch":
            items = query_block.get("prefixsearch") or []
            titles.extend(item["title"] for item in items if item.get("title"))

        cont = payload.get("continue") or {}
        if continue_param in cont:
            continuation = {continue_param: cont[continue_param]}
        elif "continue" in cont:
            continuation = {"continue": cont["continue"]}
        else:
            break

    # Deduplicate while preserving discovery order
    seen: set[str] = set()
    deduped: list[str] = []
    for t in titles:
        if t not in seen:
            seen.add(t)
            deduped.append(t)
    return deduped[:max_records], None


def discover_and_fetch_mediawiki(
    cache_name: str,
    url: str,
    discovery_mode: str = "search",
    discovery_query: Optional[str] = None,
    max_records: int = 1000,
    headers_json: Optional[str] = None,
    query_params_json: Optional[str] = None,
    should_cache_results: bool = False,
) -> dict:
    """Discover MediaWiki/Fandom titles first, normalize pages in batches, and optionally cache.

    Mirrors call_rest_api conventions: extends any existing JSON list stored at
    agentUtil.get_db_path(cache_name) when should_cache_results=True. When False,
    returns a small sample plus discovery/fetch counts to keep agent context bounded.

    Args:
        cache_name: Index for the data (used with agentUtil.get_db_path).
        url: MediaWiki Action API endpoint (e.g., "https://elderscrolls.fandom.com/api.php").
        discovery_mode: Title discovery mode ("search", "allpages", "categorymembers", "prefixsearch").
        discovery_query: Query string, prefix, or category title (e.g., "Category:Daedric Princes").
        max_records: Maximum titles to discover and extract (clamped to 1..1000).
        headers_json: Optional JSON string of HTTP headers (e.g., '{"User-Agent": "..."}').
        query_params_json: Optional JSON string of extra MediaWiki query params (e.g., namespace).
        should_cache_results: If True, writes/extends the cache file and returns status only.

    Returns:
        Dictionary containing success flag, counts, cache metadata, or sample records.
    """
    if not cache_name or not url:
        return {"success": False, "error": "both cache_name and url are required to save data"}

    bounded_max = max(1, min(max_records, 1000))

    try:
        headers = json.loads(headers_json) if headers_json else {}
        base_params = json.loads(query_params_json) if query_params_json else {}
    except json.JSONDecodeError as e:
        return {"success": False, "error": f"Invalid JSON in headers_json or query_params_json: {e}"}

    try:
        discovered_titles, disc_err = _discover_wiki_titles(
            url=url,
            discovery_mode=discovery_mode,
            discovery_query=discovery_query,
            max_records=bounded_max,
            headers=headers,
            base_params=base_params,
        )
        if disc_err:
            return {"success": False, "error": disc_err}

        if not discovered_titles:
            return {
                "success": True,
                "discovered_count": 0,
                "entries_fetched": 0,
                "message": "No matching titles discovered",
                "sample": [] if not should_cache_results else None,
            }

        normalized_records: list[dict] = []
        batch_size = 50

        for i in range(0, len(discovered_titles), batch_size):
            chunk = discovered_titles[i : i + batch_size]
            params = {
                **base_params,
                "action": "query",
                "titles": "|".join(chunk),
                "redirects": "1",
                "prop": "extracts|pageprops|info",
                "explaintext": "1",
                "exsectionformat": "plain",
                "inprop": "url",
                "format": "json",
                "formatversion": "2",
            }
            resp = call_rest_api_unsafe(url, "GET", json.dumps(headers) if headers else None, json.dumps(params))
            if not resp.get("ok"):
                return {
                    "success": False,
                    "error": resp.get("error", "Batch page fetch failed"),
                    "discovered_count": len(discovered_titles),
                    "entries_fetched_before_error": len(normalized_records),
                }

            pages = ((resp.get("data") or {}).get("query") or {}).get("pages") or []
            for page in pages:
                if not page.get("missing"):
                    normalized_records.append(_normalize_wiki_page(page))

        data_count = len(normalized_records)
        logging.debug(f"discover_and_fetch_mediawiki: fetched {data_count} records")

        if not should_cache_results:
            response_data = agentUtil.truncate_data_response(normalized_records)
            return {
                "ok": True,
                "data": response_data,
                "truncated": True,
                "metadata": "Result is truncated to 3 responses per list. Original size per list is listed as an element in list. Use this as a guide for caching the remaining data."
            }
        else:
            return _cache_data(cache_name, normalized_records)

    except Exception as e:
        logging.error(f"discover_and_fetch_mediawiki: error thrown {e}")
        return {"success": False, "error": str(e)}


def call_rest_api_unsafe(
    url: str, 
    method: str = "GET", 
    headers_json: Optional[str] = None, 
    query_params_json: Optional[str] = None,
    body_json: Optional[str] = None, 
    truncate_response: bool = False
) -> dict:
    try:
        headers = json.loads(headers_json) if headers_json else {}
        params = json.loads(query_params_json) if query_params_json else None
        json_body = json.loads(body_json) if body_json else None

        if method.upper() not in ["GET", "POST"]:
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
            # and the ammount of data that is available... within reason
            response_data = agentUtil.truncate_data_response(response_data)
            return {
                "status_code": response.status_code,
                "ok": response.is_success,
                "data": response_data,
                "truncated": True,
                "metadata": "Result is truncated to 3 responses per list. Original size per list is listed as an element in list. Use this as a guide for caching the remaining data."
            }

        return {
            "status_code": response.status_code,
            "ok": response.is_success,
            "data": response_data,
        }
    except Exception as e:
        return {"status_code": None, "ok": False, "error": str(e)}


def call_rest_api(
    cache_name: str, 
    url: str,
    result_path: str, 
    method: str = "GET", 
    headers_json: Optional[str] = None, 
    query_params_json: Optional[str] = None,
    body_json: Optional[str] = None, 
    should_cache_results: bool = False
) -> dict:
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
        should_cache_results: Detemines whether the function will cache the result or not. If not, function will return a sample of the data. If we are caching, only the status of the caching is returned

    Returns:
        dictionary containing if the operation succeeded and other metadata 
    """
    if not cache_name or not url:
        return {"success": False, "error": "both cache_name and url are required to save data"}

    if not should_cache_results:
        return call_rest_api_unsafe(url, method, headers_json, query_params_json, body_json, True)

    try:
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
                
        return _cache_data(cache_name, query_result)
    
    except Exception as e:
        logging.error(f"call_rest_api: error thrown {e}")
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
    tools=[agentUtil.sample_data_from_cache],
)

data_discovery_agent = Agent(
    name='data_discovery_agent',
    model='gemini-3.6-flash',
    description='Agent responsible for scraping the internet and discovering the data sources for the requested information.',
    instruction=agentUtil.get_file_contents('src\\prompts\\dataDiscoveryPrompt.md'),
    sub_agents=[],
    mode="single_turn",
    tools=[AgentTool(agent=google_search_agent), AgentTool(agent=verify_result_agent), call_rest_api, discover_and_fetch_mediawiki]
)