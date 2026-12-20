# AI Assistants

Five Python projects built on Google's Gemini API. Each one tries a different technique on a problem I've seen in Kenyan businesses, from a SACCO answering member questions to a freelancer pricing a job.

## Projects

Strongest first:

| Project | Technique it shows | Problem it solves |
|---|---|---|
| [AI Proposal Assistant](AI%20Proposal%20Assistant/README.md) | Two-step pipeline (analyse, then write), deterministic pricing, FastAPI, mocked-Gemini tests in CI | A freelancer turns a client brief into a priced proposal in seconds |
| [Property Inquiry Extractor](2%20-%20Property%20Inquiry/README.md) | Structured JSON output against a schema, Google Sheets OAuth | An estate agent logs what each tenant is looking for without retyping it |
| [Tea Harvest Assistant](4%20-%20Tea%20Harvest%20Assistant/README.md) | Function calling to live weather APIs | An estate supervisor asks if conditions suit picking today |
| [Pharmacy Chatbot](3%20-%20Pharmacy%20Chatbot/README.md) | Multi-turn chat with guardrails in the system prompt | A pharmacy answers routine questions on hours, services and prescriptions |
| [Matatu SACCO Assistant](1%20-%20Matatu%20Assistant/README.md) | System-prompt grounding, error handling and logging | A SACCO answers members' questions on balances, meetings and fees |

## What I learned across them

- Keep facts and numbers in code or data, and let the model handle language. The Proposal Assistant calculates prices in Python for this reason.
- Ask for structured output when the result feeds another system. The Property Extractor's JSON goes straight into a spreadsheet.
- Tell the model what not to do: don't invent stock, prices, refunds or medical advice, and hand off to a person when unsure.
- Handle the API failing (bad key, rate limit, network) with a clear message rather than a stack trace.

## Setup

These projects use the shared virtual environment at the repository root (see the [main README](../README.md)). Add your key to the root `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```

Some projects need more (OpenWeather, Google OAuth); their READMEs say which. The Matatu Assistant sets its model in code rather than reading `GEMINI_MODEL`.

## Where this could go next

- Move the shared Gemini client, retry and error handling into one small module instead of repeating it in each script.
- Add offline tests with a fake Gemini client to the four smaller projects, as the Proposal Assistant already has.
- Put the strongest assistants behind a simple web page or WhatsApp so non-technical users can try them.
