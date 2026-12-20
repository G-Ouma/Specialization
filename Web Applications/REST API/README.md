# Poultry Egg Production API

**Record each shed's daily egg count and see the totals.**

A Flask app for a poultry farm: a form to log eggs collected per shed per day, a table of all records with a running total, and a JSON API behind it.

## What it shows

- A REST API with `POST` and `GET` on one resource
- Validation with clear errors: every field required, dates as `YYYY-MM-DD`, counts as whole numbers of zero or more. Good requests return 201, bad ones 400.
- A front end that loads the records from the API and refreshes after each new entry

## Run it

From this folder, with the shared environment active (see the [main README](../../README.md)):

```powershell
python -m pip install -r requirements.txt
python main.py
```

Open http://127.0.0.1:5000.

## API

`POST /api/eggs` adds a record:

```json
{ "shed": "Shed A", "date": "2026-11-20", "count": 250 }
```

`GET /api/eggs` returns `records` (sorted by date and shed, each with a running total), `total_records` and `total_eggs`.

## Limits today

- Records live in memory and are lost when the server restarts.
- The running total covers all sheds together, not each shed.
- No editing, deleting or sign-in.

## Improvements I'd make next

- Save records in SQLite with SQLAlchemy, and add edit and delete endpoints.
- Show totals per shed and per week, with a simple chart of lay rate over time.
- Add pytest tests with Flask's test client for each validation rule.
