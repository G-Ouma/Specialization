# Duplicate Player Finder

When the same player is entered twice, their matches and goals are split between two records, so both records are wrong. This project finds those duplicates, joins them without losing anything, and can undo a wrong merge.

- **Warns** when a new player looks like someone who is already there, and says why.
- **Merges** two records into one, with every match and goal.
- **Undoes** a merge that turns out to be wrong, and keeps a history of who did what.

**[Try it live](https://duplicate-player-finder.onrender.com)** The free server sleeps when nobody uses it, so the first page can take about a minute. The made-up players are reset each time it starts.

Built with FastAPI, PostgreSQL, SQLAlchemy and plain JavaScript. All clubs, players and matches are made up. Names are random combinations of common names, so a match with a real person is a coincidence.

![Adding Muhamad Onyango shows that Mohamed Onyango, with the same date of birth and club, is likely the same player](docs/add-player.png)

## Adding a player

The page checks for lookalikes before anything is saved, and shows the two records side by side with the reasons.

- **Same person:** nothing is added, and the page shows the record to use.
- **Different person:** the user says why. The reason is kept, and that pair is not flagged again.
- **Likely match:** the player can't be saved until every likely match has a reason. The server enforces this too, not only the page.

If two people add the same player at the same moment, the second one still gets the warning, because adding happens one at a time.

## Merging two records

![Two records of Stephen Otieno side by side, with the totals after merging in a third column](docs/merge.png)

The Review duplicates page lists every suspected pair. Opening one shows both records and what the merged record will look like.

1. **Choose** which record to keep, and which details to keep where they differ.
2. **Lock.** Both records are locked, so nobody else can change them halfway.
3. **Move.** Every match and event goes to the kept record. Each changed row is logged with its old and new values.
4. **Hide.** The other record is hidden, not deleted, and its ID leads to the kept one.
5. **Check.** If the new totals don't add up, everything is cancelled.

Steps 2 to 5 are one transaction, so either all of it is saved or none of it is.

**When both records are in the same match:** if they were opponents, the merge is refused. If they were on the same team, the user enters the minutes the player really played.

**During a live match:** an event sent for a record that is being merged waits a moment, then goes to the kept record.

## Undoing a merge

![The undo page shows both records as they will be, and lists two events entered after the merge](docs/undo.png)

The History page lists every merge: who did it, when and why. Undo reads the log and puts back exactly the rows the merge changed. Before anything is saved, the page shows how both records will look.

- **Entered after the merge:** a new match stays with the kept record. A new event stays in its match, so it follows that match if it goes back to the other record. All of these are listed for a person to check.
- **Changed after the merge:** if somebody has corrected a detail, some minutes or an event since, that correction is left alone. Changes to details and minutes are shown with the old value.
- **Several merges on one player:** the newest is undone first, because later merges build on earlier ones.
- **The log is never erased.** An undone merge stays in the history with who undid it and why.

## Who can do what

There are no logins yet. The pages offer three made-up users. Everyone can add players, but only Grace, the reviewer, can merge them or undo a merge. Because anyone can pick any name, this shows the idea and protects nothing until there are logins.

## Run it

You need Python 3.12 or newer and PostgreSQL. Create two empty databases, `duplicates` and `duplicates_test`, then add their addresses to the `.env` file in the repository's main folder:

```
DUPLICATES_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/duplicates
DUPLICATES_TEST_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/duplicates_test
```

From this folder, install the packages, add the made-up data and start the app, then open http://localhost:8000:

```
pip install -r requirements.txt
python -m app.sample_data
python -m uvicorn app.main:app
```

To start again with fresh players, run `python -m app.sample_data --replace`. It deletes everything in the `duplicates` database first.

## For developers

### How duplicates are spotted

The app only suggests. A person always decides, because a name alone can't settle it.

1. **Find candidates.** PostgreSQL's `pg_trgm` finds players with a roughly similar name, and an index keeps it fast. Accents, apostrophes and common spellings such as Mohamed and Muhammad are evened out first. Players with the same date of birth are included too.
2. **Weigh the details.** Names, date of birth, club, position and shirt number add or remove points, and every reason is kept so it can be shown. The result is "likely the same", "possibly the same" or no warning.

Two rules are worth knowing:

- Achieng and Ochieng are one letter apart but are different names, so a typing mistake only counts when the first letter agrees.
- Two records that played against each other can't be one person, so they are never flagged.

#### How well it works

`python -m app.quality` measures it on 20 made-up seasons that were not used to choose the points:

| | Result |
|---|---|
| Duplicates caught | 314 of 320 (98%) |
| Wrong warnings | 0 of 314 |

The missed pairs it shows are typed with an initial, such as "F. Ali" for "Felix Cheruiyot Ali", with no date of birth. In these seasons both entries always have the same club; when the club was hidden in a separate trial, 298 of 320 (93%) were caught.

The mistakes in this data are made up too, so real data could give different results.

### Limits

- Checking one new player took about 40 ms with 20,000 players in the database. Checking all 20,000 against each other took about a minute and a half, so a large system should do that in the background.
- "Different people" is remembered for that pair of records only. If one of them is later merged into a third record, that record can be flagged against the other again.
- The list of common spellings is short, and names outside it rely on the similarity search.

### How the data is stored

- **Totals are never stored.** Goals and minutes are counted from match rows, so when a merge moves the rows, the totals are right.
- **A merged record is hidden, not deleted.** It points to the record that was kept, so old links still work.
- **Every row a merge changes has its own place in the log**, with its values before and after. Undo reads that log.
- **The database enforces the important rules itself.** A player appears once in a match, an event needs an appearance, and a record can only be in one active merge at a time.

### The API

| Request | What it does |
|---|---|
| `POST /players/check` | Returns lookalikes with the reasons, and saves nothing |
| `POST /players` | Adds a player, or answers 409 with the lookalikes when one is likely the same |
| `GET /players/{id}` | A player with totals counted from their matches |
| `GET /duplicates` | Suspected pairs, strongest first |
| `POST /duplicates/dismiss` | Marks a pair as different people |
| `POST /merges/preview` | Shows both records and any shared matches, and saves nothing |
| `POST /merges` | Merges one record into another |
| `GET /merges` | The latest 200 merges, newest first |
| `POST /merges/{id}/undo/preview` | Shows what an undo would do, and saves nothing |
| `POST /merges/{id}/undo` | Undoes a merge |
| `POST /matches/{id}/events` | Records a live event, such as a goal |
| `GET /options` | The clubs, positions and users to choose from |

With the app running, `/docs` lists every field.

### The made-up data

One season for 8 clubs: 56 matches and 144 player records. 16 players are entered twice, with typical mistakes such as swapped names, a different spelling or a missing date of birth. Four pairs of different people share a name, to check they are not mistaken for duplicates.

The script knows which records are duplicates, so spotting can be marked against the right answers.

### The tests

```
pip install pytest httpx2
python -m pytest
```

They run on a real PostgreSQL database, also on every pull request. Some of them do two things at the same moment, such as two people merging the same player, to check that the locks hold.

The tests delete everything in the test database, and refuse to run if its name doesn't contain "test".

### Putting it online

The live version runs on free Render and Neon plans. Render installs `requirements.txt` in this folder, and starts the app with:

```
python -m app.sample_data --replace && uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

`DUPLICATES_DATABASE_URL` is set in Render. Use Neon's direct address, not the pooled one, and a database that holds nothing else, because every start deletes what is in it.

## Improvements I'd make next

- Logins, so that only a real reviewer can merge and undo.
- Check the spotting on real typing mistakes, and adjust the points to them.
- Look for duplicates in the background, so a large list opens at once.
