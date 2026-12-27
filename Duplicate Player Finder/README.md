# Duplicate Player Finder

When the same player is entered twice, their matches and goals are split between two records, so both records are wrong. This project finds those duplicates, joins them without losing anything, and can undo a wrong merge.

All clubs, players and matches are made up. Names are random combinations of common names, so a match with a real person is a coincidence.

**Status: in progress.** The database and the made-up data are ready. Next come spotting duplicates, warning when one is about to be added, merging, and undo.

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

From this folder:

```
pip install -r requirements.txt pytest
python -m app.sample_data
python -m pytest
```

The tests delete everything in the test database, and refuse to run if its name doesn't contain "test".
