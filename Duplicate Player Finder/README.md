# Duplicate Player Finder

When the same player is entered twice, their matches and goals are split between two records, so both records are wrong. This project finds those duplicates, joins them without losing anything, and can undo a wrong merge.

All clubs, players and matches are made up. Names are random combinations of common names, so a match with a real person is a coincidence.

**Status: in progress.** You can add players and get warned about duplicates. Next come merging and undo.

![Adding Muhamad Onyango shows that Mohamed Onyango, with the same date of birth and club, is likely the same player](docs/add-player.png)

## Adding a player

The page checks for lookalikes before anything is saved, and shows the two records side by side with the reasons.

- **Same person:** nothing is added, and the page shows the record to use.
- **Different person:** the user says why. The reason is kept, and that pair is not flagged again.
- **Likely match:** the player can't be saved until every likely match has a reason. The server enforces this too, not only the page.

If two people add the same player at the same moment, the second one still gets the warning, because adding happens one at a time.

There are no logins yet. The page offers three made-up users, so the names on decisions are only for the demo.

### The API

| Request | What it does |
|---|---|
| `POST /players/check` | Returns lookalikes with the reasons, and saves nothing |
| `POST /players` | Adds a player, or answers 409 with the lookalikes when one is likely the same |
| `GET /players/{id}` | A player with totals counted from their matches |
| `GET /options` | The clubs, positions and users to choose from |

With the app running, `/docs` lists every field.

## How duplicates are spotted

The app only suggests. A person always decides, because a name alone can't settle it.

1. **Find candidates.** PostgreSQL's `pg_trgm` finds players with a roughly similar name, and an index keeps it fast. Accents, apostrophes and common spellings such as Mohamed and Muhammad are evened out first. Players with the same date of birth are included too.
2. **Weigh the details.** Names, date of birth, club, position and shirt number add or remove points, and every reason is kept so it can be shown. The result is "likely the same", "possibly the same" or no warning.

Two rules are worth knowing:

- Achieng and Ochieng are one letter apart but are different names, so a typing mistake only counts when the first letter agrees.
- Two records that played against each other can't be one person, so they are never flagged.

### How well it works

`python -m app.quality` measures it on 20 made-up seasons that were not used to choose the points:

| | Result |
|---|---|
| Duplicates caught | 314 of 320 (98%) |
| Wrong warnings | 0 of 314 |

The missed pairs it shows are typed with an initial, such as "F. Ali" for "Felix Cheruiyot Ali", with no date of birth. In these seasons both entries always have the same club; when the club was hidden in a separate trial, 298 of 320 (93%) were caught.

The mistakes in this data are made up too, so real data could give different results.

### Limits

- Checking one new player took about 40 ms with 20,000 players in the database. Checking all 20,000 against each other took about a minute and a half, so a large system should do that in the background.
- The list of common spellings is short, and names outside it rely on the similarity search.

## How the data is stored

- **Totals are never stored.** Goals and minutes are counted from match rows, so when a merge moves the rows, the totals are right.
- **A merged record is hidden, not deleted.** It points to the record that was kept, so old links can still work.
- **Every row a merge changes has its own place in the log**, with its values before and after. Undo will read that log.
- **The database enforces the important rules itself.** A player appears once in a match, an event needs an appearance, and a record can only be in one active merge at a time.

## The made-up data

One season for 8 clubs: 56 matches and 144 player records. 16 players are entered twice, with typical mistakes such as swapped names, a different spelling or a missing date of birth. Four pairs of different people share a name, to check they are not mistaken for duplicates.

The script knows which records are duplicates, so spotting can be marked against the right answers.

## Run it

You need Python 3.12 or newer and PostgreSQL. Create two empty databases, `duplicates` and `duplicates_test`, then add their addresses to the `.env` file in the repository's main folder:

```
DUPLICATES_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/duplicates
DUPLICATES_TEST_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/duplicates_test
```

From this folder, install the packages, add the made-up data, measure the spotting and run the tests:

```
pip install -r requirements.txt pytest httpx2
python -m app.sample_data
python -m app.quality
python -m pytest
```

Then start the app and open http://localhost:8000:

```
python -m uvicorn app.main:app --reload
```

The tests delete everything in the test database, and refuse to run if its name doesn't contain "test".
