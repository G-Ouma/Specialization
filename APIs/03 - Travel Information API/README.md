# Travel Information API

Type a Kenyan city and get its weather plus facts about the country, from two APIs chained together. Each successful lookup is saved to a history file.

## How it works

1. OpenWeather returns the city's temperature, conditions, humidity, wind speed and country code.
2. That country code goes to REST Countries for the region, population and currency.
3. The combined result, with a timestamp, is added to `travel_history.json` (git-ignored).

Timeouts, failed requests and missing fields each get a clear message.

## Run it

With the shared environment active (see the [main README](../../README.md)) and both keys in the root `.env`:

```env
OPENWEATHER_API_KEY=your_openweather_api_key
REST_COUNTRIES_API_KEY=your_rest_countries_api_key
```

```powershell
python day3_travel_info.py
```

## What I practised

Passing one API's response into another request, timeouts and error handling, timestamps, and reading and writing JSON files.

## Limits and improvements

- The search adds `,KE`, so only Kenyan cities work. Next step: let the user pick the country.
- Store the history in SQLite and add a command to show past searches.
- Add tests that replay saved API responses so they run without keys.
