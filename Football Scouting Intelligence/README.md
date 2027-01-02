# Football Scouting Intelligence

**Find the player your squad is missing, in plain words.**

**Try it live:** https://scouting-tool-13ok.onrender.com
(free hosting: the first visit after a quiet spell can take about a minute to wake up)

A scouting tool for team managers and scouts. Tell it what your team needs, such as more goals or a better goalkeeper, and it shows the best fits from every league it covers, explains each one in plain words, and helps you build a shortlist to hand to your coach. No statistics background needed.

![Find a player results with the scout assistant open](docs/screenshots/find-a-player-assistant.png)

## What you can do

- **Start from your team's need.** The home page asks "What does your team need?" with ten choices: more goals, more chances, move the ball forward, more crosses, win headers up front, keep the ball, win the ball back, win tackles, stop goals, and a better goalkeeper.
- **Or pick a position on the pitch.** Choose your formation (4-3-3, 4-2-3-1, 4-4-2, 3-5-2, 3-4-3, 5-3-2 or 4-3-2-1), tap a shirt, then pick what you want from that position, such as "more crosses" from a wing-back.
- **See the best fits first.** Results show the top 9 with a fit score out of 100, a one-line headline, season facts ("Scores every 71 minutes") and ratings as dots out of 10, coloured from red (weak) through grey (average) to green (strong). Show more for the rest.
- **Read a one-page scout report.** A one-sentence summary, strengths, things to watch out for, and a bar for each skill against players in the same position and league. Print it or save it as a PDF.
- **Find similar players in other leagues.** Every report ends with players who play a similar style elsewhere, and says why ("Like Jamie Vardy, strong at scoring goals"). This is how you find a cheaper alternative to a player you can't afford.
- **Spot hidden gems.** Tick "Hidden gems only" to see players at less attacking teams who do more than their team would predict, with the reason on each card.
- **Compare two players head to head.** Who wins more skills, a verdict in words, and a bar for each skill.
- **Build a shortlist.** Save players with a note, link each to the need they fill, and mark what to watch. Turn it into a printable coach report with your scouting brief.
- **Goalkeepers too.** Keepers are ranked on shot stopping, goals prevented, claiming crosses and sweeping.
- **Ask the scout assistant.** A chat button in the corner. Ask in your own words ("a striker who wins headers, not from the Premier League", "compare the top two", "add him to my shortlist") and it searches, explains and opens the pages for you.
- **Dig into the numbers.** The Scout table shows every player, with filters, sorting, column sets and a CSV download for analysts.
- **Use it on your phone.** Every page works on small phones, down to an iPhone SE.

| Scout report | On a phone |
|---|---|
| ![A scout report for a striker](docs/screenshots/scout-report.png) | ![Find a player on a phone, with role choices for a wing-back](docs/screenshots/phone-results.png) |

## How players are judged

Each player is compared with players in **the same position, in their own league and season**. "Top 5% for scoring goals" means better than 95% of strikers in that league. This is why the best striker in a smaller league can rank as high as the best striker in a bigger one: the tool finds standout players anywhere, rather than saying who is better across leagues.

Players need at least 10 full games (900 minutes) to appear in Find a player and similar players, so a striker with two lucky goals in 40 minutes doesn't top the list. Rankings elsewhere need at least 5 full games, and players below that get a small-sample warning.

## The data

The tool runs on [StatsBomb Open Data](https://github.com/statsbomb/open-data): every event of every match in the 2015/16 Premier League, La Liga, Serie A and Ligue 1, plus the 2023 Africa Cup of Nations. That's 2,633 players and 2,791 player seasons. Data provided by StatsBomb.

StatsBomb's open data has no ages, transfer values or contracts, so "cheaper" means a similar player from a smaller league or club. The tool is built so another data source, such as a league's own player data, can replace StatsBomb without changing the pages.

## Limits today

- One season per league (2015/16), plus AFCON 2023.
- Shortlists and the scouting brief are saved in your browser, so they don't follow you to another device yet. There are no user accounts.
- A goal counts the same in every league: there's no league-strength adjustment yet.
- The assistant answers up to 20 questions a day for each visitor, and has a daily limit for the whole site. The rest of the app keeps working when either is reached.

## What's next

Planned work is tracked in [GitHub issues](https://github.com/G-Ouma/Specialization/issues): scout accounts so shortlists follow you, and more seasons and leagues.

---

## For developers

Everything below is about how the tool is built and run.

### Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL (Neon in production), SQLAlchemy, psycopg, Alembic migrations |
| Data processing | StatsBomb event data, pandas |
| AI | A self-hosted open model, Google Gemini or Claude, through a tool-calling loop |
| Frontend | HTML, CSS, vanilla JavaScript (served by FastAPI) |
| Testing | pytest with a dedicated PostgreSQL test database; GitHub Actions on every pull request |
| Hosting | Render web service |

### How it fits together

```
StatsBomb events --> app/statsbomb.py --> data/processed/*.csv --> app/import_data.py --> PostgreSQL
                                                                                       |
browser pages (frontend/*.js) <--JSON--> FastAPI (app/main.py) <--SQLAlchemy-----------+
                                          |-- scouting.py, report.py, similarity.py, player_table.py
                                          +-- assistant.py <--tool calls--> our own model, Gemini or Claude
```

### Project structure

```
Football Scouting Intelligence/
├── app/
│   ├── main.py              # FastAPI app, API routes and the static frontend
│   ├── gateway/             # Front layer for every request: rules, limits, request numbers, usage record
│   ├── database.py          # Engine, sessions, Alembic config
│   ├── prepare_database.py  # Runs on every deploy: migrations, then data import if needed
│   ├── models/              # Player, Team, Competition, Season, PlayerStatistics, PlayerStyle, AIUsage, APIRequest, APILimit
│   ├── statsbomb.py         # Build player season stats from StatsBomb events and lineups
│   ├── import_data.py       # Import the processed CSV into PostgreSQL
│   ├── queries.py           # Search, percentiles, profiles, leaderboards, name suggestions
│   ├── scouting.py          # Find a player: roles, weights and fit scores
│   ├── report.py            # Scout report: summary, strengths, watch-outs
│   ├── similarity.py        # Similar players across leagues
│   ├── gems.py              # Hidden gems model (ridge regression)
│   ├── similarity_check.py  # Measures how well similar players works
│   ├── styles.py            # Playing styles: k-means clustering on per-90 percentiles
│   ├── player_table.py      # Scout table rows and CSV export
│   ├── plain_language.py    # Numbers turned into plain words
│   ├── text.py              # Accent-free search keys
│   ├── assistant.py         # Scout assistant tool loop, usage log and daily cap
│   ├── private_ai.py        # Client for an AI model we host ourselves
│   ├── ai_checks.py         # Spots facts in an AI answer that our data didn't supply
│   ├── ai_cache.py          # Saved AI answers
│   ├── verdict.py           # Written verdict for the coach print
│   ├── assistant_eval.py    # Checks the assistant against evals/assistant_questions.json
│   └── schemas.py           # Pydantic response models
├── data/processed/          # statsbomb_player_seasons.csv, ready for import
├── docs/screenshots/        # Images used in this README
├── evals/                   # Questions for the assistant check
├── frontend/                # index.html, style.css and one script per feature
├── migrations/              # Alembic migrations 0001 to 0010
├── tests/                   # Model, query, import, migration, API and assistant tests
└── requirements.txt
```

### Data pipeline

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

### Data model

- **Player:** name, nationality, main position and a stable `external_id` from the data source. Names are not unique, because two players can share one.
- **Team:** name and `external_id`. **Competition:** name and country, unique together, since Kenya and England both have a "Premier League". **Season:** name.
- **PlayerStatistics:** one record per player, team, competition and season (enforced as unique), including the position played that season. Holds passing, attacking, defensive, crossing, possession and per-90 metrics plus estimated minutes.

### Local setup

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

   Open http://127.0.0.1:8000 for the app and http://127.0.0.1:8000/docs for the interactive API docs.

### Database migrations

The schema is versioned with [Alembic](https://alembic.sqlalchemy.org/), in `migrations/`. Run these from the `Football Scouting Intelligence` folder:

| Task | Command |
|---|---|
| Upgrade a database to the latest schema | `alembic upgrade head` |
| Record a schema change after editing the models | `alembic revision --autogenerate -m "Describe the change"`, then read the generated file |
| Check the models and migrations agree | `alembic check` |
| See which version a database is on | `alembic current` |

A database created before migrations existed, such as the first deployed database, already has the version 1.0.0 tables. Mark it as being on the baseline once, then upgrade:

```powershell
alembic stamp 0001
alembic upgrade head
```

### API endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/dashboard` | Dashboard statistics |
| GET | `/competitions` | Competitions and seasons that have data, with player counts |
| GET | `/players` | Search player seasons (`name`, `position`, `minimum_goals`, `minimum_assists`, `competition`, `season`, `skip`, `limit`), each with team and league |
| GET | `/players/count` | Count players matching the same filters |
| GET | `/scouting/roles` | Roles you can search for, with their positions and metrics |
| GET | `/scouting/search` | Candidates for a role (`role`, optional `competition`, `season`, `exclude_competition`, `nationality`, `minimum_minutes` (default 900), `hidden_gems`, `limit`) |
| GET | `/players/{player_name}/profile` | Player scouting profile |
| GET | `/players/compare` | Compare two players (`player1`, `player2`, `mode`, `comparison_type`, optional `competition`, `season`, `team`) |
| GET | `/players/table` | Scout table rows with values and percentiles (`name`, `position`, `competition`, `season`, `exclude_competition`, `nationality`, `style`, `minimum_minutes`, repeated `top=metric:percent`, `sort`, `order`, `limit`, `offset`) |
| GET | `/players/table.csv` | The same filters as a CSV download, with optional repeated `columns` |
| GET | `/styles` | Playing styles, with the positions each covers |
| GET | `/players/suggest` | Name suggestions for a type-ahead (`q`, `limit`), accents ignored |
| GET | `/players/{player_name}/report` | Plain-language scout report |
| GET | `/players/{player_name}/similar` | Closest styles from any league (`limit`, `competition`, `exclude_competition`, `include_same_team`, `same_style`, `minimum_minutes` (default 900)) |
| GET | `/players/leaderboard` | Top players for a statistic (`statistic`, `limit`, optional `position`, `minimum_minutes`, `competition`, `season`) |
| GET | `/ai/status` | Whether the scout assistant is switched on |
| POST | `/ai/verdict` | A written "who should we sign and why" for up to 6 players (`players`, optional `needs`, `extra`) |
| POST | `/ai/chat` | One turn of the scout assistant conversation (see Scout assistant below) |

### API gateway

Every request passes through one front layer, `app/gateway/`, before it reaches the tool:

- **A rule for each address** (`rules.py`). An address without one is closed, and a test fails until it gets one, so add a line there with every new endpoint.
- **A number for each request**, sent back in the `X-Request-ID` header. If something breaks, the page shows the number too.
- **A size limit.** A request body over 100 KB is refused with a 413.
- **Limits for each visitor** (`limits.py`, amounts in `rules.py`): 120 searches and reports a minute, 5 CSV downloads an hour, and 20 assistant answers a day, written verdicts included. Over a limit the reply is a 429 that says when to try again, and the page shows that message. Visitors are told apart by network address, so people on one office network share a limit. `AI_DAILY_LIMIT` still caps the whole site. Set `GATEWAY_LIMITS=off` (Render: Environment) to switch these limits off, for example for a demo.
- **A record of use** in `api_requests`: time, caller, address, result and how long it took. It leaves out what people type: a report is recorded as `/players/{player_name}/report`, without the name. Visitors get a label made from their network address with a secret, not the address itself. Records are deleted after 30 days, when the app next starts. Page files and health checks aren't recorded.

Look a request up by its number:

```powershell
python -m app.gateway.record 3f9a1c20b7de
```

Two more optional settings: `GATEWAY_SECRET` is the secret behind the visitors' labels (without it, a hash of `DATABASE_URL` is used), and `CLIENT_ADDRESS_HEADER` names the header that holds the visitor's address behind a proxy. On Render it is `CF-Connecting-IP` without setting anything.

### Minimum minutes

Per-90 rates and accuracy figures swing wildly over small samples, so rankings only count players with at least **450 minutes** (five full matches), set by `DEFAULT_MINIMUM_MINUTES` in `app/queries.py`:

- **Leaderboards (API):** per-90 and accuracy boards leave out players below the threshold; totals such as goals keep everyone. Pass `minimum_minutes` to change it.
- **Percentiles and profile ranks:** a player is compared with qualified peers in the same position and in the same league and season, using per-90 values. Choosing a competition or season in a comparison compares across that selection instead. Players missing a statistic are left out of that metric rather than counted as zero.
- **Players below the threshold** still see their bars, flagged with a small-sample warning, but get no overall rating, strengths or weaknesses.

### How playing styles work

`app/styles.py` groups players by how they play with k-means clustering (scikit-learn), trained on our own data. No data leaves the backend.

1. Players with at least 900 minutes are split into attackers, midfielders, full-backs, centre-backs and goalkeepers.
2. Each player's per-90 stats become percentiles within their position group, league and season.
3. Clustering starts from a hand-written prototype per style, such as "a target man wins headers and gets into the box", and moves each one to the middle of the players who really play that way. Each final cluster takes the name of the prototype it ends up closest to.
4. Results are saved in `player_styles`, retrained by `app/prepare_database.py` when the data or model changes. Bump `MODEL_VERSION` after editing the prototypes.

The names are a judgement call. There is no "correct answer" in the data to score them against, so check them by looking at who lands in each group. A player between two styles is labelled a mix.

### How similar players are found

`app/similarity.py` compares players on the stats that describe style for their position group, ranked within their league and season. The smaller the average gap, the higher the match. `same_style` keeps only players in the same playing style.

To check it, `python -m app.similarity_check` uses players with records at two clubs or competitions. A good search should put a player's other record near the top of their own list. There are few such players (10 pairs at 900+ minutes, 68 at 450+), so treat the result as a guide.

### How hidden gems are found

`app/gems.py` looks for players who do more than their team would predict. A striker in a side that rarely attacks gets fewer shots, so the normal ranking can miss them.

1. For each stat, a ridge regression learns how much it depends on the team: the passes, shots and goals of the player's team-mates.
2. The model is always tested on clubs it was not trained on. Stats the team doesn't explain are left alone. On this data the team explains about half of how many passes a midfielder completes, 10 to 20% of shooting and scoring, and none of tackling.
3. Players are ranked again on what they did beyond what their team would predict.
4. A gem scores 75 or more, plays outside the league's top-scoring teams, and has few goals and assists. Leagues with fewer than 10 players for a role are skipped.

Run `python -m app.gems` to retrain and print how much the team explains each stat. Bump `MODEL_VERSION` after changing the model. One season can't prove that a gem is a good signing; that needs later seasons.

### How Find a Player scores candidates

Each role in `app/scouting.py` lists the positions it draws from and the per-90 stats that matter, with weights. A goal-scoring forward, for example, is a striker, winger or attacking midfielder, weighted 50% on goals per 90, 25% on shots per 90 and 25% on box touches per 90.

A candidate's score (0 to 100) is the weighted average of their percentiles on those stats, ranked against everyone else who fits the role in the same league and season, with at least 900 minutes by default. Scoring within each league means the best scorer in a smaller league scores as high as the best scorer in a bigger one. That makes it a tool for finding standout players anywhere, not a measure of who is better across leagues.

### Scout assistant (AI)

A floating "Ask the assistant" button opens a chat. Until a scout opens it, the app works exactly as before. In the chat, the scout asks in plain words ("a striker who wins headers, not from the Premier League", "compare the top two", "add him to my shortlist") and the assistant does it.

- **How it works:** `POST /ai/chat` runs a tool-calling loop with a model we host ourselves (see below), Google Gemini (free tier; model from `GEMINI_MODEL`) or, if no Gemini key is set, Claude (`AI_MODEL`, default `claude-haiku-5-5`). The tools call the app's own functions: `find_players` (the Find a player search), `scout_report`, `similar_players`, `open_page` and `add_to_shortlist`. Every number in a reply comes from our data. Tools that change the page return "actions", which `frontend/assistant.js` carries out: showing results, opening a report or comparison, adding to the shortlist.
- **Switch it on:** set `GEMINI_API_KEY` and `GEMINI_MODEL` (Render: Environment), or `ANTHROPIC_API_KEY` for Claude. Gemini wins when both are set. Without a key the button is hidden. `AI_ASSISTANT=off` turns it off again.
- **Use our own model:** set `PRIVATE_AI_URL` and `PRIVATE_AI_MODEL` to run the assistant and the written verdict on an open model on our own server, so nothing goes to an outside AI service. `app/private_ai.py` works with any server that offers the OpenAI-style chat address, such as [Ollama](https://ollama.com) or vLLM. When `PRIVATE_AI_URL` is set, Gemini and Claude are never used, even if the server is down. Optional: `PRIVATE_AI_KEY` for a server that asks for a key, and `PRIVATE_AI_REASONING` (`none` or `low`) so thinking models answer faster. With Ollama, set `OLLAMA_CONTEXT_LENGTH=16384`, because a long chat doesn't fit in the default. Use `https` unless the model runs on the same machine as the app.
- **Made-up answers are blocked:** small open models sometimes answer from memory. `app/ai_checks.py` looks for names, numbers, ages and preferred feet in our own model's answer that our data didn't supply. The model gets one chance to correct itself; after that the scout is told the answer was left out. If a request needs ages, prices or preferred feet and the answer doesn't say we lack them, the app adds that line itself.
- **Cost control:** every call to the AI service is logged in `ai_usage` with its tokens. `AI_DAILY_LIMIT` (default 300 calls) caps a day's use; `GEMINI_MODEL` or `AI_MODEL` changes the model. One scout message is usually 2 calls (search, then answer).
- **Saved answers:** `app/ai_cache.py` keeps each finished answer for 30 days, so asking the same thing again uses no call. The key is a hash of the model, the instructions, the conversation and the version of the player data, so new data always gets a new answer. The question itself is not stored.
- **Written verdict:** the coach print can start with a short "who should we sign and why". `app/verdict.py` sends only the needs and playing styles, the scout's own words in the brief and the ratings on the report, never the scout's notes on a player. It rejects a verdict that names none of the players or uses a number that isn't in the ratings.
- **Checking the prompt:** `python -m app.assistant_eval` sends the requests in `evals/assistant_questions.json` to whichever model is set up (about 22 turns, free on our own model or within Gemini's free-tier limits) and reports which searches came out wrong and how long each took. Run it before switching to a different model. The unit tests use a scripted fake and cost nothing.
- **Data:** the conversation, the league list and the tool results go to the AI service. Company data should not go to an outside AI service without approval.

### Testing

Tests run against `TEST_DATABASE_URL`, which is cleared and reseeded with sample data before each test. Never point it at the production database.

```powershell
python -m pytest
```

### Deployment (Render)

The app is deployed as a Render web service. The database is PostgreSQL on Neon (free tier), so it doesn't expire like Render's free database. FastAPI serves both the API and the frontend, so there is a single service.

- **Root directory:** `Football Scouting Intelligence`
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `python -m app.prepare_database && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Environment variable:** `DATABASE_URL` set to the Neon database's connection string, with the scheme changed from `postgresql://` to `postgresql+psycopg://` (only psycopg 3 is installed)
- **Health check path:** `/health`
- **Schema changes and data:** `app/prepare_database.py` runs before the app on every start. It marks a version 1.0.0 database as the `0001` baseline once, applies any new migrations, and loads the StatsBomb data if no StatsBomb players are there yet. Render's free plan has no shell, so this replaces running `alembic` by hand.

### Known technical limitations

- League strength is not adjusted, so cross-league leaderboards treat a goal in any league as equal.
- The minutes floor is the same for a 38-game league and a 7-game tournament; pass a lower `minimum_minutes` for tournaments.
- No authentication: all data is public.
- `prepare_database` runs migrations at start-up, which is safe with one server; with several, run migrations as a separate release step.
- Render's free tier sleeps when idle, so the first request after a pause can be slow.
