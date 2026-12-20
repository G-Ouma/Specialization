# Tea Harvest Assistant

**Ask "Is it a good time to pick tea?" and get an answer based on Kericho's live weather.**

A command-line assistant for a tea estate in Kericho. Gemini decides when a question needs the weather and calls a Python function that fetches it, then explains whether conditions suit harvesting. Greetings and general questions are answered without a weather lookup.

## What it shows

- Gemini function calling: the model chooses when to call `get_weather()`
- Combining two weather sources: current conditions from OpenWeather and the next six hours of rain, temperature and humidity from Open-Meteo
- Turning numbers into cautious, plain advice

## The harvesting rules

| Condition | Rule in the prompt |
|---|---|
| Temperature | 15–25°C preferred; above 28°C unfavourable; outside 15–25°C needs a caution |
| Humidity | Below 70% preferred |
| Rain | Unfavourable if raining now or forecast in the next six hours |

These are my starting assumptions, not agronomic standards. An estate would set its own.

## Run it

With the shared environment active (see the [main README](../../README.md)) and this in the root `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
OPENWEATHER_API_KEY=your_openweather_api_key
```

```powershell
python main.py   # type exit to stop
```

Open-Meteo needs no key.

## Limits today

- The location is fixed to Kericho (-0.3676, 35.2831).
- Each question is sent on its own, so there's no follow-up memory.
- Weather and Gemini errors come back as raw text.

## Improvements I'd make next

- Let the user pick an estate or enter coordinates, and read the thresholds from a config file.
- Keep a chat session so follow-ups like "what about tomorrow morning?" work.
- Test the decision rules in plain Python with saved weather responses, separate from the AI wording.
- Send a morning SMS to the supervisor with the day's picking window.
