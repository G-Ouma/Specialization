# API Basics

My first API calls: looking up Kenya in the REST Countries API and printing its name, capital, population and currency.

## Files

- `day1_api.py` looks up Kenya and prints the main facts.
- `test.py` looks up the country code `KE` using `REST_COUNTRIES_API_KEY` from the root `.env`, and prints the full response.

## Run it

With the shared environment active (see the [main README](../../README.md)):

```powershell
python day1_api.py
python test.py
```

`day1_api.py` has a demo authorisation value written in. It isn't a real secret, and real keys belong in `.env`.

## What I practised

GET requests with `requests`, authorisation headers, checking the status code, and reading nested JSON fields.

## Improvements I'd make next

- Accept any country name or code as an argument.
- Move the demo value into `.env` like `test.py` does, and wrap the lookup in a function the later exercises can reuse.
