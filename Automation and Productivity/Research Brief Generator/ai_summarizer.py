import os
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from google import genai

load_dotenv()

CACHE_FILE = Path(__file__).parent / "cache" / "ai_cache.json"
PROMPT_VERSION = 1

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL")

if not api_key:
    raise ValueError("GEMINI_API_KEY is missing.")

if not model:
    raise ValueError("GEMINI_MODEL is missing.")

client = genai.Client(api_key=api_key)


def load_ai_cache() -> dict:
    if not CACHE_FILE.exists():
        return {}

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        print("AI cache could not be loaded. Starting fresh.")
        return {}


def save_ai_cache(cache: dict) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_file = CACHE_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(cache, file, indent=4, ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())

    os.replace(temp_file, CACHE_FILE)


def summarize_research(topic: str, research_results: list, force_refresh: bool = False) -> str:
    if not topic.strip():
        raise ValueError("Research topic cannot be empty.")

    if not research_results:
        raise ValueError("No research results provided.")

    research_hash = hashlib.sha256(json.dumps(research_results, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    cache_key = hashlib.sha256(f"{topic.lower().strip()}|{model}|{PROMPT_VERSION}|{research_hash}".encode()).hexdigest()

    cache = load_ai_cache()

    if cache_key in cache and not force_refresh:
        print("Using cached AI analysis...")
        return cache[cache_key]["summary"]

    print("Generating AI research analysis...")

    sources = "\n\n".join(
        f"Source {index}:\nTitle: {result['title']}\nContent: {result['content']}\nURL: {result['url']}"
        for index, result in enumerate(research_results, start=1)
    )

    prompt = f"""
    You are a professional research analyst.

    Analyze the following research findings about: {topic}

    RESEARCH SOURCES:
    {sources}

    Produce a professional research analysis containing:

    1. Executive Summary
    2. Background and Context
    3. Key Findings
    4. Analysis and Implications
    5. Limitations and Research Gaps
    6. Recommendations
    7. References

    Instructions:
    - Synthesize information across sources.
    - Use clear, professional language.
    - Distinguish established findings from opinions and predictions.
    - Do not invent facts, statistics or references.
    - Include source URLs when supporting findings.
    - Highlight conflicting or insufficient evidence.
    - State explicitly when information is unavailable.
    """

    response = client.models.generate_content(model=model, contents=prompt)

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    cache[cache_key] = {
        "topic": topic,
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "research_hash": research_hash,
        "cached_at": datetime.now(timezone.utc).isoformat(),
        "summary": response.text
    }

    save_ai_cache(cache)
    print("AI analysis saved to cache.")

    return response.text
