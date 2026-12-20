# Football Scouting Intelligence

A scouting analytics platform for identifying, evaluating, comparing and ranking football players from performance data. Scouts can search players, open scouting profiles, compare two players against positional peers and browse statistical leaderboards.

The dataset is built from [StatsBomb Open Data](https://github.com/statsbomb/open-data): 2,791 player seasons from the 2015/16 Premier League, La Liga, Serie A and Ligue 1, plus the 2023 Africa Cup of Nations. Data provided by StatsBomb.

An earlier version used generated National Super League data as a placeholder; it has been replaced with real match data.

## Features

- **Manager home:** the first screen asks "What does your team need?" (more goals, more chances, win the ball back, stop goals), or lets a manager tap a position on a pitch. Results are cards in plain words: a one-line headline, season facts ("Scores every 135 minutes") and ratings as dots out of 10. Scouts get the **Scout table**. The wording comes from `app/plain_language.py`.
- **Scout report:** each player card opens a one-page report (`/players/{name}/report`, `app/report.py`): a one-sentence summary, season facts, strengths, things to watch out for and a bar per skill against an average player in the same position and league. It has its own link (`#report/<name>`) and prints or saves as PDF.
- **Similar players:** the end of each scout report lists the closest styles from every league (`/players/{name}/similar`, `app/similarity.py`). Each player is profiled by their percentiles on the report's skills within their own position, league and season, so a striker in a smaller league can match one in a bigger league; each match says why ("Like Jamie Vardy, strong at scoring goals") and how they differ most.
- **Compare:** a head-to-head of two players (`#compare/<a>/<b>`): skills won, a verdict in words and a bar per skill, with name suggestions as you type (`/players/suggest`).
- **Shortlist:** add players from their card or report, keep a note on each, and compare up to four side by side as dots out of 10. Saved in the browser (`localStorage`) until user accounts exist.
- **Scout table:** every player in one table (`/players/table`, `app/player_table.py`). Filter by name, position, league, nationality and minutes, add up to three skill filters ("top 25% for scoring goals"), switch column sets (attacking, creating, passing, defending, discipline) or pick columns, sort by any column and download the result as CSV (`/players/table.csv`). Cells are tinted by percentile within the player's position and league.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL, SQLAlchemy, psycopg |
| Data processing | pandas |
| Frontend | HTML, CSS, vanilla JavaScript (served by FastAPI) |
| Testing | pytest with a dedicated PostgreSQL test database |
| Hosting | Render (web service and PostgreSQL) |

## Project structure

```
Football Scouting Intelligence/
├── app/
│   ├── main.py          # FastAPI app, API routes and static frontend
│   ├── database.py      # Engine, sessions and table creation
│   ├── queries.py       # Search, comparison, percentile and leaderboard logic
│   ├── schemas.py       # Pydantic response models
│   ├── statsbomb.py     # Build player season stats from StatsBomb events and lineups
│   ├── import_data.py   # Import processed player season stats into PostgreSQL
│   └── models/          # Player, Team, Competition, Season, PlayerStatistics
├── data/
│   └── processed/       # statsbomb_player_seasons.csv, ready for import
├── frontend/            # index.html, style.css, script.js
├── tests/               # Model, query, import and API tests
└── requirements.txt
```

## Data pipeline

The processed CSV is committed, so a fresh clone can import straight away. To rebuild it from StatsBomb (about 2 minutes, downloading around 1,500 matches):

```powershell
python -m app.statsbomb          # rebuild data/processed/statsbomb_player_seasons.csv
python -m app.statsbomb --list   # see every competition StatsBomb offers
```

`app/statsbomb.py` downloads each match's events and lineups and adds them up per player, team, competition and season:

- **Minutes** come from the lineups: the time in each position, period by period, including added time.
- **Position** is the one the player spent the most minutes in, grouped into the app's seven positions.
- **Counts** come from events: goals and shots (penalty shootouts excluded), assists and key passes (together, chances created), passes (throw-ins excluded), crosses, progressive passes (complete or not, moving at least 10 yards forward and ending in the opponents' half), dribbles, tackles, interceptions, clearances, blocks, aerial duels, ball recoveries and losses, fouls and cards.
- **Rates** (pass accuracy and so on) and **per-90** figures are worked out from those totals.

Only competitions where StatsBomb has every match are included (`DEFAULT_COMPETITIONS`). The 2015/16 Bundesliga, for example, has 34 of its 306 matches, which would skew rankings. If you publish analysis from this data, credit StatsBomb as the source.

## Data model

- **Player:** name, nationality, main position and a stable `external_id` from the data source. Names are not unique, because two players can share one.
- **Team:** name and `external_id`. **Competition:** name and country, unique together, since Kenya and England both have a "Premier League". **Season:** name.
- **PlayerStatistics:** one record per player, team, competition and season (enforced as unique), including the position played that season. Holds passing, attacking, defensive, crossing, possession and per-90 metrics plus estimated minutes.

## Local setup

The project uses the shared virtual environment and `.env` file at the repository root (see the [root README](../README.md)).

1. Install dependencies from the repository root, with the venv active:

   ```powershell
   python -m pip install -r "Football Scouting Intelligence/requirements.txt"
   ```

2. Create two PostgreSQL databases, one for the app and one for tests, and add them to the root `.env`:

   ```
   DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/football_scouting
   TEST_DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/football_scouting_test
   ```

3. Run the remaining commands from the `Football Scouting Intelligence` folder:

   ```powershell
   cd "Football Scouting Intelligence"
   ```

4. Check the connections and bring the database up to the latest schema:

   ```powershell
   python -m app.database
   ```

   This runs the Alembic migrations on `DATABASE_URL` and creates the test tables.

5. Import the player data:

   ```powershell
   python -m app.import_data
   ```

   Re-running the import updates existing statistics rather than duplicating them. Add `--replace` to delete all existing player data first, for example to remove the old generated NSL data.

6. Start the app:

   ```powershell
   uvicorn app.main:app --reload
   ```

   Open http://127.0.0.1:8000 for the dashboard and http://127.0.0.1:8000/docs for the interactive API docs.

## Database migrations

The schema is versioned with [Alembic](https://alembic.sqlalchemy.org/), in `migrations/`. Run these from the `Football Scouting Intelligence` folder:

| Task | Command |
|---|---|
| Upgrade a database to the latest schema | `alembic upgrade head` |
| Record a schema change after editing the models | `alembic revision --autogenerate -m "Describe the change"`, then read the generated file |
| Check the models and migrations agree | `alembic check` |
| See which version a database is on | `alembic current` |

A database created before migrations existed, such as the first Render database, already has the version 1.0.0 tables. Mark it as being on the baseline once, then upgrade:

```powershell
alembic stamp 0001
alembic upgrade head
```

## API endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/dashboard` | Dashboard statistics |
| GET | `/competitions` | Competitions and seasons that have data, with player counts |
| GET | `/players` | Search player seasons (`name`, `position`, `minimum_goals`, `minimum_assists`, `competition`, `season`, `skip`, `limit`), each with team and league |
| GET | `/players/count` | Count players matching the same filters |
| GET | `/scouting/roles` | Roles you can search for, with their positions and metrics |
| GET | `/scouting/search` | Candidates for a role (`role`, optional `competition`, `season`, `exclude_competition`, `nationality`, `minimum_minutes` (default 900), `limit`) |
| GET | `/players/{player_name}/profile` | Player scouting profile |
| GET | `/players/compare` | Compare two players (`player1`, `player2`, `mode`, `comparison_type`, optional `competition`, `season`, `team`) |
| GET | `/players/table` | Scout table rows with values and percentiles (`name`, `position`, `competition`, `season`, `exclude_competition`, `nationality`, `minimum_minutes`, repeated `top=metric:percent`, `sort`, `order`, `limit`, `offset`) |
| GET | `/players/table.csv` | The same filters as a CSV download, with optional repeated `columns` |
| GET | `/players/suggest` | Name suggestions for a type-ahead (`q`, `limit`), accents ignored |
| GET | `/players/{player_name}/report` | Plain-language scout report |
| GET | `/players/{player_name}/similar` | Closest styles from any league (`limit`, `competition`, `exclude_competition`, `include_same_team`, `minimum_minutes` (default 900)) |
| GET | `/players/leaderboard` | Top players for a statistic (`statistic`, `limit`, optional `position`, `minimum_minutes`, `competition`, `season`) |

## Minimum minutes

Per-90 rates and accuracy figures swing wildly over small samples, so rankings only count players with at least **450 minutes** (five full matches), set by `DEFAULT_MINIMUM_MINUTES` in `app/queries.py`:

- **Leaderboards:** per-90 and accuracy boards leave out players below the threshold; totals such as goals keep everyone. Pass `minimum_minutes` to change it.
- **Percentiles and profile ranks:** a player is compared with qualified peers in the same position and in the same league and season, using per-90 values. Choosing a competition or season in a comparison compares across that selection instead. Players missing a statistic are left out of that metric rather than counted as zero.
- **Players below the threshold** still see their bars, flagged with a small-sample warning, but get no overall rating, strengths or weaknesses.

## How Find a Player scores candidates

Each role in `app/scouting.py` lists the positions it draws from and the per-90 stats that matter, with weights. A goal-scoring forward, for example, is a striker, winger or attacking midfielder, weighted 50% on goals per 90, 25% on shots per 90 and 25% on box touches per 90.

A candidate's score (0 to 100) is the weighted average of their percentiles on those stats, ranked against everyone else who fits the role in the same league and season, with at least 900 minutes by default. Scoring within each league means the best scorer in a smaller league scores as high as the best scorer in a bigger one. That makes it a tool for finding standout players anywhere, not a measure of who is better across leagues.

## Scout assistant (AI)

A floating "Ask the assistant" button opens a chat. Until a scout opens it, the app works exactly as before. In the chat, the scout asks in plain words ("a striker who wins headers, not from the Premier League", "compare the top two", "add him to my shortlist") and the assistant does it.

- **How it works:** `POST /ai/chat` runs a tool-calling loop with Google Gemini (free tier; model from `GEMINI_MODEL`) or, if no Gemini key is set, Claude (`AI_MODEL`, default `claude-haiku-5-5`). The tools call the app's own functions: `find_players` (the Find a player search), `scout_report`, `similar_players`, `open_page` and `add_to_shortlist`. Every number in a reply comes from our data. Tools that change the page return "actions", which `frontend/assistant.js` carries out: showing results, opening a report or comparison, adding to the shortlist.
- **Switch it on:** set `GEMINI_API_KEY` and `GEMINI_MODEL` (Render: Environment), or `ANTHROPIC_API_KEY` for Claude. Gemini wins when both are set. Without a key the button is hidden. `AI_ASSISTANT=off` turns it off again.
- **Cost control:** every call to the AI service is logged in `ai_usage` with its tokens. `AI_DAILY_LIMIT` (default 300 calls) caps a day's use; `GEMINI_MODEL` or `AI_MODEL` changes the model. One scout message is usually 2 calls (search, then answer).
- **Checking the prompt:** `python -m app.assistant_eval` sends the requests in `evals/assistant_questions.json` to the live model (about 22 turns, free within Gemini's free-tier limits) and reports which searches came out wrong. The unit tests use a scripted fake and cost nothing.
- **Data:** the conversation, the league list and the tool results go to the AI service. Company data should not go to an outside AI service without approval.

## Testing

Tests run against `TEST_DATABASE_URL`, which is cleared and reseeded with sample data before each test. Never point it at the production database.

```powershell
python -m pytest
```

## Deployment (Render)

The app is deployed as a Render web service backed by a Render PostgreSQL database. FastAPI serves both the API and the frontend, so there is a single service.

- **Root directory:** `Football Scouting Intelligence`
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `python -m app.prepare_database && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment variable:** `DATABASE_URL` set to the Render database's connection string, with the scheme changed from `postgresql://` to `postgresql+psycopg://` (only psycopg 3 is installed)
- **Health check path:** `/health`
- **Schema changes and data:** `app/prepare_database.py` runs before the app on every start. It marks a version 1.0.0 database as the `0001` baseline once, applies any new migrations, and loads the StatsBomb data if no StatsBomb players are there yet. Render's free plan has no shell, so this replaces running `alembic` by hand.

## Known limitations

- League strength is not adjusted yet, so cross-league leaderboards treat a goal in any league as equal.
- The minutes floor is the same for a 38-game league and a 7-game tournament; lower it on the leaderboard for tournaments.
- No authentication yet: all data is public.
- Render's free tier sleeps when idle, so the first request after a pause can be slow.

## Roadmap

Planned work is tracked in [GitHub issues](https://github.com/G-Ouma/Specialization/issues), including validation of comparisons and leaderboards, a repeatable data update pipeline, more seasons and competitions, AI-assisted player similarity and reports, authentication, shortlists and PDF export.
