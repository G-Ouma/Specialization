import os
import json
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()

CACHE_FILE = Path(__file__).parent / "cache" / "research_cache.json"
CACHE_VERSION = 1

client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


def load_cache() -> dict:
    if not CACHE_FILE.exists():
        return {"cache_version": CACHE_VERSION, "searches": {}}

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            cache = json.load(file)

        if cache.get("cache_version") != CACHE_VERSION or not isinstance(cache.get("searches"), dict):
            print("Cache version mismatch or invalid structure. Starting fresh.")
            return {"cache_version": CACHE_VERSION, "searches": {}}

        return cache

    except (json.JSONDecodeError, OSError, AttributeError) as error:
        print(f"Cache could not be loaded: {error}")
        return {"cache_version": CACHE_VERSION, "searches": {}}


def save_cache(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_file = CACHE_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(cache, file, indent=4, ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())

    os.replace(temp_file, CACHE_FILE)


def research_topic(topic: str, force_refresh: bool = False) -> list:

    if not topic.strip():
        raise ValueError("Research topic cannot be empty.")

    if not os.getenv("TAVILY_API_KEY"):
        raise ValueError("TAVILY_API_KEY is missing from the root .env file.")

    search_depth = "advanced"
    max_results = 5
    cache = load_cache()
    cache_key = " ".join(topic.lower().split())

    cached_search = cache["searches"].get(cache_key)

    if cached_search and not force_refresh and cached_search.get("search_depth") == search_depth and cached_search.get("max_results") == max_results:
        print("Using cached research results...")
        return cached_search["results"]

    print("Searching the web with Tavily...")

    response = client.search(query=topic, search_depth=search_depth, max_results=max_results)

    research_results = [{"title": result["title"], "content": result["content"], "url": result["url"]} for result in response["results"]]

    cache["searches"][cache_key] = {
        "topic": topic,
        "search_depth": search_depth,
        "max_results": max_results,
        "cached_at": datetime.now(timezone.utc).isoformat(),
        "results": research_results
    }

    save_cache(cache)
    print("Research results saved to cache.")

    return research_results
