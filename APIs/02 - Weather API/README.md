# Weather API

Gets the current temperature, conditions and humidity for a city from OpenWeather.

## Run it

Add your key to the root `.env`, then, with the shared environment active (see the [main README](../../README.md)):

```env
OPENWEATHER_API_KEY=your_openweather_api_key
```

```powershell
python day2_weather.py
```

Set the `city` variable in `day2_weather.py` to a real city first: the checked-in value is a placeholder, so it shows the city-not-found message until you change it.

## What I practised

Building a request with an API key and metric units, reading weather fields from JSON, and giving a clear message for a bad key (401), an unknown city (404) and too many requests (429).

## Improvements I'd make next

- Take the city from the command line (`python day2_weather.py Kisumu`).
- Add a short forecast using OpenWeather's forecast endpoint.
