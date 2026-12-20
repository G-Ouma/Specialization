# API Exercises

Four short exercises from my first weeks with APIs: calling REST services from Python and from the browser, reading JSON, handling errors and keeping keys out of code. Later projects in this repository build on all of it.

| Exercise | What it does | Key idea |
|---|---|---|
| [01 - API Basics](01%20-%20API%20Basics/README.md) | Looks up Kenya in the REST Countries API | GET requests, headers, nested JSON |
| [02 - Weather API](02%20-%20Weather%20API/README.md) | Current weather for a city from OpenWeather | API keys from `.env`, status-code handling |
| [03 - Travel Information API](03%20-%20Travel%20Information%20API/README.md) | Weather plus country facts for a Kenyan city, saved to a history file | Chaining two APIs, timeouts, JSON files |
| [04 - Browser Country Lookup](04%20-%20Browser%20Country%20Lookup/README.md) | A web page that searches for a country and shows its flag | `fetch()`, `async/await`, why secrets don't belong in the browser |

## Setup

The Python exercises use the shared virtual environment at the repository root (see the [main README](../README.md)). Add the keys to the root `.env`:

```env
OPENWEATHER_API_KEY=your_openweather_api_key
REST_COUNTRIES_API_KEY=your_rest_countries_api_key
```

## Where this could go next

- Fold the three Python scripts into one small command-line tool (`travel weather Nairobi`, `travel country KE`) with a shared API client.
- Add tests that replay saved API responses, so they run without a network or keys.
- Accept the city as an argument instead of editing the script.
