"""The scout assistant: a conversation that searches, reads reports and drives the page.

The scout opens the floating assistant and talks in plain words. The AI answers using
tools that call the app's own functions (find_candidates, get_scout_report,
find_similar_players), so every number it mentions comes from our data. Some tools
also ask the page to do something (show search results, open a report, add a player to
the shortlist); those come back to the browser as "actions".

The AI can be a model we host ourselves (PRIVATE_AI_URL, see app/private_ai.py), which keeps
everything on our own servers and is the only one used when it is set. Otherwise it is
turned on by setting GEMINI_API_KEY and GEMINI_MODEL (Google Gemini, which has a free
tier), or ANTHROPIC_API_KEY (Claude). Gemini is used when both are set. AI_ASSISTANT=off
turns it off again. Each call
to the AI service is logged in ai_usage with its tokens, and AI_DAILY_LIMIT caps the
calls per day. A repeated question gets the saved answer (app/ai_cache.py) and uses no call.
"""

import json
import logging
import os
from datetime import datetime, timezone

from sqlalchemy import func

from app.ai_cache import answer_key, save_answer, saved_answer
from app.ai_checks import invented_facts, missing_data_note
from app.database import SessionLocal
from app.models import AIUsage, Competition, PlayerStatistics
from app.plain_language import METRIC_LABELS
from app.private_ai import PrivateAI, PrivateAIError, is_set as private_ai_is_set, make_private_client, message_text
from app.report import get_scout_report
from app.scouting import ROLES, SCOUTING_MINIMUM_MINUTES, find_candidates
from app.similarity import find_similar_players
from app.text import search_key

# Haiku is the cheapest model and handles the app's short scouting questions.
# Set AI_MODEL=claude-opus-5-5 for harder questions.
AI_MODEL = os.getenv("AI_MODEL", "claude-haiku-5-5")
# Models that accept the server-side refusal fallback (Haiku does not).
FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}
AI_DAILY_LIMIT = int(os.getenv("AI_DAILY_LIMIT", "300"))
MAX_MODEL_CALLS = 6        # per scout message: enough for search, report and an answer
MAX_TURNS = 30             # messages kept from the conversation
MAX_MESSAGE_LENGTH = 2000
MINUTE_CHOICES = [450, 900, 1350, 1800]  # the game counts the Find a player page offers
POSITIONS = sorted({position for _, positions, _ in ROLES.values() for position in positions})
PAGES = ["find", "report", "compare", "shortlist"]


class AssistantError(Exception):
    """Something to tell the scout in plain words, with the HTTP status to send."""

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.status_code = status_code


def ai_provider():
    """Which AI the assistant uses: "private", "gemini", "claude", or None when it is off."""
    if os.getenv("AI_ASSISTANT", "on").lower() == "off":
        return None
    if private_ai_is_set():
        # Half set up means off, never a quiet switch to an outside service
        return "private" if os.getenv("PRIVATE_AI_MODEL") else None
    if os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL"):
        return "gemini"
    if os.getenv("ANTHROPIC_API_KEY"):
        return "claude"
    return None


def model_name():
    return {"private": os.getenv("PRIVATE_AI_MODEL"), "gemini": os.getenv("GEMINI_MODEL")}.get(ai_provider(), AI_MODEL)


def assistant_enabled():
    return ai_provider() is not None


def make_client():
    """The client for our own model, Gemini or Claude, or None when the assistant is off."""
    provider = ai_provider()
    if provider == "private":
        return make_private_client()
    if provider == "gemini":
        from google import genai

        return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    if provider == "claude":
        import anthropic

        return anthropic.Anthropic()
    return None


# ---------- Tools ----------

def nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def tool(name, description, properties):
    return {
        "name": name,
        "description": description,
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
    }


ROLE_FIELD = {"type": "string", "enum": list(ROLES)}

TOOLS = [
    tool(
        "find_players",
        "Rank players for one need, the same search as the Find a player page. The results are also shown on the "
        "scout's page. Use null for any filter the scout did not ask for. hidden_gems keeps only players at less "
        "attacking teams who do more than their team would predict; use it for hidden gems, underrated or overlooked players.",
        {
            "role": ROLE_FIELD,
            "position": nullable({"type": "string", "enum": POSITIONS}),
            "competition": nullable({"type": "string"}),
            "exclude_competition": nullable({"type": "string"}),
            "nationality": nullable({"type": "string"}),
            "minimum_games": nullable({"type": "integer"}),
            "hidden_gems": nullable({"type": "boolean"}),
        },
    ),
    tool(
        "scout_report",
        "A player's scout report: ratings against players in the same position, league and season, season facts, "
        "strengths and things to watch out for.",
        {"player": {"type": "string"}},
    ),
    tool(
        "similar_players",
        "Players whose style is closest to a player, from every league or one league.",
        {"player": {"type": "string"}, "competition": nullable({"type": "string"})},
    ),
    tool(
        "open_page",
        "Show a page to the scout: find (search results), report (one player), compare (two players side by side) "
        "or shortlist.",
        {
            "page": {"type": "string", "enum": PAGES},
            "player": nullable({"type": "string"}),
            "other_player": nullable({"type": "string"}),
        },
    ),
    tool(
        "add_to_shortlist",
        "Add a player to the scout's shortlist, with the need they were found for. Only when the scout asks.",
        {"player": {"type": "string"}, "need": nullable(ROLE_FIELD)},
    ),
]


def describe_roles():
    lines = []
    for key, (label, positions, weights) in ROLES.items():
        skills = ", ".join(METRIC_LABELS.get(metric, metric).lower() for metric in weights)
        lines.append(f"- {key}: {label} ({', '.join(positions)}), ranked on {skills}")
    return "\n".join(lines)


def system_prompt(competitions):
    return f"""You are the scout assistant inside a football scouting tool. You help a club's scouts and team managers find and judge players. Many of them don't read statistics, so speak like an experienced scout: plain words, short answers.

What the tool holds: StatsBomb open data for these competitions: {", ".join(competitions)}. One season each. There is no age, height, preferred foot, price, wage, contract or injury data; say so when asked, and work with what there is.

Ratings are percentiles against players in the same position, league and season: 90 means better than 9 in 10 of them, 50 is average. Describe them in words ("one of the best", "above average", "a weak point") rather than quoting percentiles, unless the scout asks for the number.

The needs the tool can rank players for:
{describe_roles()}

How to work:
- Use the tools for every fact about a player. Never make up a player, a number or a judgement the data doesn't support.
- find_players shows its results on the scout's page, so don't list more than the top three or four in your answer; point to the page for the rest.
- Use league names exactly as listed above. "Games" are full games of 90 minutes; a "regular starter" has about 20.
- Open a page when it helps the scout see what you are talking about, or when they ask.
- Add players to the shortlist only when the scout asks.
- Keep answers under 120 words unless the scout asks for more. No markdown headings; short paragraphs or a short list are fine.
- Write player names in full, exactly as the tools give them, so the page can link them to their reports.
- End with one to three next steps the scout might want, each on its own line starting with ">> ", written as the scout would say it, e.g. ">> Open Andy Carroll's report" or ">> Compare the top two". Don't also ask about them in the text above.
- If a request is not about scouting players, say briefly what you can help with."""


def competition_names(session):
    rows = session.query(Competition.name).join(PlayerStatistics, PlayerStatistics.competition_id == Competition.id).distinct().all()
    return sorted(name for (name,) in rows)


def match_competition(value, names):
    if not value:
        return None
    wanted = search_key(value)
    match = next((name for name in names if search_key(name) == wanted), None)
    if match is None:
        raise ValueError(f"No league called {value!r}. Leagues we hold: {', '.join(names)}.")
    return match


def nearest_minutes(games):
    if not games:
        return SCOUTING_MINIMUM_MINUTES
    return min(MINUTE_CHOICES, key=lambda minutes: abs(minutes - games * 90))


def compact_ratings(ratings):
    return [{"skill": item["label"], "band": item["band"], "percentile": item["percentile"]} for item in ratings]


class ToolRunner:
    """Runs the model's tool calls against our data and collects what the page should do."""

    def __init__(self, session_factory, competitions):
        self.session_factory = session_factory
        self.competitions = competitions
        self.actions = []
        self.finished = True  # False when the reply is an apology, which should not be saved
        self.players = set()  # every player the tools returned, so the page can link their names

    def run(self, name, arguments):
        handler = getattr(self, f"tool_{name}", None)
        if handler is None:
            raise ValueError(f"Unknown tool {name}.")
        return handler(**arguments)

    def report(self, player):
        report = get_scout_report(player, session_factory=self.session_factory)
        if report is None:
            raise ValueError(f"No player called {player!r}. Check the spelling, or search first.")
        self.players.add(report["name"])
        return report

    def tool_find_players(self, role, position, competition, exclude_competition, nationality, minimum_games, hidden_gems):
        filters = {
            "role": role,
            "position": position if position in ROLES[role][1] else None,
            "competition": match_competition(competition, self.competitions),
            "exclude_competition": match_competition(exclude_competition, self.competitions),
            "nationality": (nationality or "").strip() or None,
            "minimum_minutes": nearest_minutes(minimum_games),
            "hidden_gems": bool(hidden_gems),
        }
        result = find_candidates(
            role, competition=filters["competition"], exclude_competition=filters["exclude_competition"],
            nationality=filters["nationality"], position=filters["position"],
            minimum_minutes=filters["minimum_minutes"], limit=8, hidden_gems=filters["hidden_gems"], session_factory=self.session_factory,
        )
        self.actions.append({"type": "show_search", **filters})
        self.players.update(item["name"] for item in result["candidates"])
        return {
            "need": result["label"],
            "total_found": result["total"],
            "top": [
                {
                    "name": item["name"], "position": item["position"], "team": item["team"],
                    "league": item["competition"], "season": item["season"], "games": item["matches"],
                    "fit_out_of_100": item["score"], "headline": item["headline"], "facts": item["facts"],
                    "playing_style": item["style"]["label"] if item["style"] else None,
                    "hidden_gem": item["hidden_gem"]["reason"] if item["hidden_gem"] else None,
                }
                for item in result["candidates"]
            ],
        }

    def tool_scout_report(self, player):
        report = self.report(player)
        return {
            "name": report["name"], "position": report["position"], "team": report["team"],
            "league": report["competition"], "season": report["season"], "nationality": report["nationality"],
            "games": report["games"], "starts": report["starts"],
            "ranked_against": f"{report['peer_count']} {report['peers']}",
            "enough_minutes": report["qualified"], "facts": report["facts"],
            "strengths": report["strengths"], "watch_outs": report["watch_outs"],
            "ratings": compact_ratings(report["ratings"]),
            "playing_style": report["style"],
        }

    def tool_similar_players(self, player, competition):
        result = find_similar_players(
            player, limit=6, competition=match_competition(competition, self.competitions),
            session_factory=self.session_factory,
        )
        if result is None:
            raise ValueError(f"No player called {player!r}.")
        self.players.add(result["player"]["name"])
        self.players.update(item["name"] for item in result["matches"])
        return {
            "player": result["player"]["name"],
            "compared_on": result["compared_on"],
            "matches": [
                {"name": item["name"], "team": item["team"], "league": item["competition"],
                 "similarity_percent": item["similarity"], "why": item["reason"],
                 "playing_style": item["style"] and item["style"]["label"]}
                for item in result["matches"]
            ],
        }

    def tool_open_page(self, page, player, other_player):
        if page in ("report", "compare"):
            if not player:
                raise ValueError(f"Say which player to open on the {page} page.")
            player = self.report(player)["name"]
        if page == "compare":
            if not other_player:
                raise ValueError("Say which second player to compare with.")
            other_player = self.report(other_player)["name"]
        self.actions.append({"type": "open_page", "page": page, "player": player, "other_player": other_player})
        return "Shown to the scout."

    def tool_add_to_shortlist(self, player, need):
        report = self.report(player)
        self.actions.append({
            "type": "add_to_shortlist", "name": report["name"], "team": report["team"],
            "competition": report["competition"], "need": need,
        })
        return f"Added {report['name']} to the shortlist."


# ---------- The conversation ----------

MAX_SUGGESTIONS = 3


def split_suggestions(text):
    """The reply without its ">> " lines, and those lines as follow-up suggestions."""
    lines, suggestions = [], []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(">>"):
            suggestion = stripped.lstrip(">").strip().strip("*").strip()
            if suggestion and len(suggestions) < MAX_SUGGESTIONS:
                suggestions.append(suggestion[:120])
        else:
            lines.append(line)
    return "\n".join(lines).strip(), suggestions


def answer(text, runner):
    reply, suggestions = split_suggestions(text)
    return {
        "reply": reply or "Done.",
        "suggestions": suggestions,
        "players": sorted(runner.players),
        "actions": runner.actions,
    }


def give_up(text, runner):
    """A polite reply when the model could not answer. It is not saved, so asking again tries again."""
    runner.finished = False
    return answer(text, runner)


def calls_today(session):
    start_of_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return session.query(func.count(AIUsage.id)).filter(AIUsage.created_at >= start_of_day).scalar()


def check_daily_limit(session):
    if calls_today(session) >= AI_DAILY_LIMIT:
        raise AssistantError("The assistant has reached today's limit. The rest of the app still works; try again tomorrow.", 429)


def record_usage(session_factory, response, model=None, input_tokens=None, output_tokens=None, kind="assistant"):
    usage = getattr(response, "usage", None)
    with session_factory() as session:
        session.add(AIUsage(
            kind=kind, model=model or AI_MODEL,
            input_tokens=input_tokens if input_tokens is not None else getattr(usage, "input_tokens", 0) or 0,
            output_tokens=output_tokens if output_tokens is not None else getattr(usage, "output_tokens", 0) or 0,
        ))
        session.commit()


def record_gemini_usage(session_factory, response, model, kind="assistant"):
    usage = getattr(response, "usage_metadata", None)
    record_usage(
        session_factory, response, model=model, kind=kind,
        input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
        output_tokens=(getattr(usage, "candidates_token_count", 0) or 0) + (getattr(usage, "thoughts_token_count", 0) or 0),
    )


def clean_history(messages):
    """The conversation as the browser sent it: alternating plain-text turns, ending with the scout's."""
    if not messages:
        raise AssistantError("Say what you're looking for.")
    history = []
    for message in messages[-MAX_TURNS:]:
        role, content = message.get("role"), " ".join(str(message.get("content") or "").split())
        if role not in ("user", "assistant") or not content:
            continue
        if len(content) > MAX_MESSAGE_LENGTH:
            raise AssistantError(f"Please keep messages under {MAX_MESSAGE_LENGTH} characters.")
        if history and history[-1]["role"] == role:
            history[-1]["content"] += "\n\n" + content
        else:
            history.append({"role": role, "content": content})
    while history and history[0]["role"] != "user":
        history.pop(0)
    if not history or history[-1]["role"] != "user":
        raise AssistantError("Say what you're looking for.")
    return history


def page_note(page, shortlist):
    names = ", ".join(item.get("name", "") for item in (shortlist or [])[:20] if item.get("name")) or "empty"
    return f"\n\n(For context, not from the scout: they are on the {page or 'find'} page. Their shortlist: {names}.)"


def request_options(system, history):
    options = {
        "model": AI_MODEL,
        "max_tokens": 4000,
        "output_config": {"effort": "low"},
        "system": system,
        "tools": TOOLS,
        "messages": history,
    }
    if AI_MODEL in FALLBACK_MODELS:
        options["betas"] = ["server-side-fallback-2026-07-01"]
        options["fallbacks"] = "default"
    return options


def chat(messages, client, page=None, shortlist=None, session_factory=SessionLocal, use_saved=True):
    """One scout message in, the assistant's reply and the page actions out.

    use_saved=False always asks the model, for checking the prompt (app/assistant_eval.py).
    """
    if client is None:
        raise AssistantError("The assistant is switched off.", 503)

    history = clean_history(messages)
    history[-1] = {"role": "user", "content": history[-1]["content"] + page_note(page, shortlist)}

    with session_factory() as session:
        competitions = competition_names(session)
        system = system_prompt(competitions)
        key = answer_key("chat", session, model_name(), system, TOOLS, history)
        saved = saved_answer(session, key) if use_saved else None
        if saved:
            return saved
        check_daily_limit(session)

    runner = ToolRunner(session_factory, competitions)
    if isinstance(client, PrivateAI):
        talk = private_chat
    else:
        talk = claude_chat if hasattr(client, "beta") else gemini_chat
    result = talk(client, system, history, runner, session_factory)
    if use_saved and runner.finished:
        save_answer(session_factory, key, "chat", result)
    return result


# ---------- Claude ----------

def claude_chat(client, system, history, runner, session_factory):
    for _ in range(MAX_MODEL_CALLS):
        response = client.beta.messages.create(**request_options(system, history))
        record_usage(session_factory, response)

        if response.stop_reason == "refusal":
            return give_up("Sorry, I can't help with that. Ask me about finding or judging players.", runner)

        # The whole reply goes back on the next call, thinking included, as the API expects
        history.append({"role": "assistant", "content": response.content})
        tool_calls = [block for block in response.content if block.type == "tool_use"]
        if response.stop_reason != "tool_use" or not tool_calls:
            return answer("\n\n".join(block.text.strip() for block in response.content if block.type == "text" and block.text.strip()), runner)

        results = []
        for call in tool_calls:
            try:
                output = runner.run(call.name, dict(call.input))
                results.append({"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(output, ensure_ascii=False, default=str)})
            except ValueError as error:
                results.append({"type": "tool_result", "tool_use_id": call.id, "content": str(error), "is_error": True})
        history.append({"role": "user", "content": results})

    return give_up("That took more steps than I can do at once. Could you ask in a simpler way?", runner)


# ---------- Gemini ----------

def gemini_parameters(schema):
    """A tool's JSON schema in the shape Gemini accepts: filters that may be null become optional."""
    properties, required = {}, []
    for name, field in schema["properties"].items():
        if "anyOf" in field:
            properties[name] = next(option for option in field["anyOf"] if option.get("type") != "null")
        else:
            properties[name] = field
            required.append(name)
    return {"type": "object", "properties": properties, "required": required}


def gemini_tools():
    from google.genai import types

    return [types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name=item["name"], description=item["description"],
            parameters_json_schema=gemini_parameters(item["input_schema"]),
        )
        for item in TOOLS
    ])]


def tool_arguments(name, arguments):
    """Every argument the tool takes, checked, with None for the ones the model left out.

    Claude's strict tools can't break the schema. Other models sometimes do, so a wrong value
    becomes a ValueError the model can read and correct.
    """
    tool_schema = next((item["input_schema"] for item in TOOLS if item["name"] == name), None)
    if tool_schema is None:
        raise ValueError(f"Unknown tool {name}.")
    if not isinstance(arguments, dict):
        raise ValueError("Send the arguments as a JSON object.")
    return {key: checked_value(key, arguments.get(key), field) for key, field in tool_schema["properties"].items()}


def checked_value(key, value, field):
    optional = "anyOf" in field
    if optional:
        field = next(option for option in field["anyOf"] if option.get("type") != "null")
    if value is None or (isinstance(value, str) and value.strip().lower() in ("", "null", "none")):
        if optional:
            return None
        raise ValueError(f"{key} is missing.")
    if field["type"] == "integer":
        try:
            return int(float(value))
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{key} must be a whole number.")
    if field["type"] == "boolean":
        return value if isinstance(value, bool) else str(value).strip().lower() == "true"
    if not isinstance(value, str):
        raise ValueError(f"{key} must be text.")
    if "enum" in field and value not in field["enum"]:
        raise ValueError(f"{key} can't be {value!r}. Use one of: {', '.join(field['enum'])}.")
    return value


def gemini_chat(client, system, history, runner, session_factory):
    from google.genai import types

    model = os.getenv("GEMINI_MODEL")
    config = types.GenerateContentConfig(
        system_instruction=system,
        tools=gemini_tools(),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        max_output_tokens=4000,
    )
    contents = [
        types.Content(role="model" if turn["role"] == "assistant" else "user", parts=[types.Part.from_text(text=turn["content"])])
        for turn in history
    ]

    for _ in range(MAX_MODEL_CALLS):
        response = client.models.generate_content(model=model, contents=contents, config=config)
        record_gemini_usage(session_factory, response, model)

        candidate = (response.candidates or [None])[0]
        if candidate is None or candidate.content is None:
            return give_up("Sorry, I can't help with that. Ask me about finding or judging players.", runner)

        # The model's turn goes back as it came, so Gemini keeps its thought signatures
        contents.append(candidate.content)
        calls = [part.function_call for part in (candidate.content.parts or []) if part.function_call]
        if not calls:
            text = "\n\n".join(part.text.strip() for part in (candidate.content.parts or []) if part.text and not part.thought and part.text.strip())
            return answer(text, runner)

        results = []
        for call in calls:
            try:
                output = {"result": runner.run(call.name, tool_arguments(call.name, dict(call.args or {})))}
            except ValueError as error:
                output = {"error": str(error)}
            results.append(types.Part(function_response=types.FunctionResponse(
                id=call.id, name=call.name, response=json.loads(json.dumps(output, ensure_ascii=False, default=str)),
            )))
        contents.append(types.Content(role="user", parts=results))

    return give_up("That took more steps than I can do at once. Could you ask in a simpler way?", runner)


# ---------- Our own model ----------

# Small models fill gaps from memory: one gave strikers made-up ages when asked for "under 23"
PRIVATE_RULES = """

Strict rules:
- You only know what the tools returned in this conversation. Never state a player's age, height, preferred foot, price, wage, contract or injuries, even if you think you remember them.
- If the scout asks for one of those, start your answer with "Our data doesn't have" and name it, then give the best match on what the data does have.
- Set a filter only when the scout asked for it. If they didn't name a league, leave the league empty.
- No tables. Name at most four players."""


NOT_BACKED = "I couldn't back up my answer with our data, so I've left it out. Any players shown on the page do come from our data. Could you ask it another way?"


def private_tools():
    """The tools in the shape model servers such as Ollama and vLLM accept."""
    return [
        {"type": "function", "function": {
            "name": item["name"], "description": item["description"],
            "parameters": gemini_parameters(item["input_schema"]),
        }}
        for item in TOOLS
    ]


def ask_private(client, messages, session_factory, tools=None, kind="assistant"):
    """One call to our own model: its message, logged like any other AI call."""
    try:
        message, tokens_in, tokens_out = client.complete(messages, tools=tools)
    except PrivateAIError:
        raise AssistantError("The assistant's own server isn't answering right now. The rest of the app still works.", 503)
    record_usage(session_factory, None, model=client.model, input_tokens=tokens_in, output_tokens=tokens_out, kind=kind)
    return message


def private_chat(client, system, history, runner, session_factory):
    messages = [{"role": "system", "content": system + PRIVATE_RULES}, *history]
    tools = private_tools()
    question = history[-1]["content"]
    sources = [turn["content"] for turn in messages]  # everything the answer may draw on
    corrected = False

    for _ in range(MAX_MODEL_CALLS):
        message = ask_private(client, messages, session_factory, tools=tools)
        calls = message.get("tool_calls") or []
        if not calls:
            text = message_text(message)
            if not text:
                return give_up("I couldn't work that out. Could you ask it another way?", runner)
            invented = invented_facts(text, "\n".join(sources), question)
            if not invented:
                return answer(missing_data_note(question, text) + text, runner)
            logging.getLogger(__name__).warning("Private AI answer not backed by our data: %s", ", ".join(invented))
            if corrected:
                return give_up(NOT_BACKED, runner)
            corrected = True
            messages += [{"role": "assistant", "content": text}, {"role": "user", "content": (
                f"These are not in the tool results: {', '.join(invented)}. Use the tools if you haven't yet, "
                "then write the answer again using only what they return."
            )}]
            continue

        messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": calls})
        for call in calls:
            name = call["function"]["name"]
            try:
                arguments = call["function"].get("arguments") or "{}"
                # Broken JSON raises a ValueError too, so the model gets to try again
                arguments = json.loads(arguments) if isinstance(arguments, str) else arguments
                output = runner.run(name, tool_arguments(name, arguments))
            except ValueError as error:
                output = {"error": str(error)}
            sources.append(json.dumps(output, ensure_ascii=False, default=str))
            messages.append({"role": "tool", "tool_call_id": call.get("id") or name, "content": sources[-1]})

    return give_up("That took more steps than I can do at once. Could you ask in a simpler way?", runner)
