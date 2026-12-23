"""Check the scout assistant's first search against typical scout requests.

Run by hand after changing the prompt, tools or model:  python -m app.assistant_eval
Each question is a real conversation turn with the AI that is set up (about 22 turns), paid
for when it is an outside service. To compare our own model with Gemini, run it once with
PRIVATE_AI_URL and PRIVATE_AI_MODEL set and once without.
A question passes when the assistant's search uses the expected need and filters.
"""

import json
import time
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
    if case.get("not_supported") and not any(word in result["reply"].lower() for word in ("no ", "n't", "n’t", "not ")):
        problems.append("should say which part of the request the data can't cover")
    return problems


def main():
    client = assistant.make_client()
    if client is None:
        raise SystemExit("Set PRIVATE_AI_URL and PRIVATE_AI_MODEL, GEMINI_API_KEY and GEMINI_MODEL, or ANTHROPIC_API_KEY first.")
    cases = json.loads(QUESTIONS.read_text())
    print(f"Asking {assistant.model_name()} ({assistant.ai_provider()})\n")
    passed, seconds = 0, []
    for case in cases:
        started = time.monotonic()
        try:
            result = assistant.chat([{"role": "user", "content": case["question"]}], client, session_factory=SessionLocal, use_saved=False)
            problems = check(case, result)
        except assistant.AssistantError as error:
            problems = [str(error)]
        seconds.append(time.monotonic() - started)
        passed += not problems
        print(f"{'FAIL' if problems else 'PASS'} {seconds[-1]:5.1f}s  {case['question']}")
        for problem in problems:
            print("     " + problem)
    print(f"\n{passed} of {len(cases)} passed, {sum(seconds) / len(seconds):.1f} seconds a question on average")


if __name__ == "__main__":
    main()
