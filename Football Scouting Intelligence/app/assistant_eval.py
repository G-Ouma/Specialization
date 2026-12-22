"""Check the scout assistant's first search against typical scout requests.

Run by hand after changing the prompt, tools or model:  python -m app.assistant_eval
Each question is a real, paid conversation turn with the AI service (about 22 turns).
A question passes when the assistant's search uses the expected need and filters.
"""

import json
from pathlib import Path

from app import assistant
from app.database import SessionLocal

QUESTIONS = Path(__file__).resolve().parent.parent / "evals" / "assistant_questions.json"
CHECKED = ["role", "position", "competition", "exclude_competition", "nationality", "minimum_minutes"]


def check(case, result):
    searches = [action for action in result["actions"] if action["type"] == "show_search"]
    if case.get("is_player_search") is False:
        return [] if not searches else ["searched although the request was not about players"]
    if not searches:
        return ["no search was run"]
    search = searches[0]
    problems = [f"{field}: wanted {case[field]!r}, got {search.get(field)!r}" for field in CHECKED
                if field in case and search.get(field) != case[field]]
    if case.get("not_supported") and not any(word in result["reply"].lower() for word in ("no ", "don't", "not ")):
        problems.append("should say which part of the request the data can't cover")
    return problems


def main():
    client = assistant.make_client()
    if client is None:
        raise SystemExit("Set GEMINI_API_KEY and GEMINI_MODEL (or ANTHROPIC_API_KEY) first.")
    cases = json.loads(QUESTIONS.read_text())
    passed = 0
    for case in cases:
        result = assistant.chat([{"role": "user", "content": case["question"]}], client, session_factory=SessionLocal, use_saved=False)
        problems = check(case, result)
        passed += not problems
        print(("PASS " if not problems else "FAIL ") + case["question"])
        for problem in problems:
            print("     " + problem)
    print(f"\n{passed} of {len(cases)} passed")


if __name__ == "__main__":
    main()
