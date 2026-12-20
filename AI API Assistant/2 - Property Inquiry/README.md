# Property Inquiry Extractor

**Turns a tenant's message into a row in the agent's spreadsheet.**

Estate agents in Nairobi get messages like *"Looking for a 3-bedroom house in Kileleshwa, budget around 80k per month"* all day, usually on WhatsApp, and copy the details into a sheet by hand. This command-line tool does the copying: Gemini pulls out the details as structured JSON, and Python appends them to Google Sheets.

## What it extracts

| Field | Example |
|---|---|
| `property_type` | house, apartment, bedsitter, townhouse, maisonette |
| `bedrooms` | 3 (only if the message says so) |
| `location` | Kileleshwa |
| `budget_kes` | 80000 ("80k" becomes a whole number in KES) |
| `rental_or_sale` | rental, sale, or empty if not stated |

Anything the message doesn't say is left empty and shown as "Not specified". The model is told not to guess.

## What it shows

- Gemini structured output against a JSON schema, so the reply is always parseable
- Normalising messy input such as "80k" into clean values
- Google Sheets API access with OAuth through `gspread`

## Run it

1. Set up the shared environment (see the [main README](../../README.md)) and add `GEMINI_API_KEY` to the root `.env`.
2. In Google Cloud, enable the Google Sheets API, create OAuth credentials for a desktop app and save the file here as `client_secret.json`.
3. Put your spreadsheet's ID in `SPREADSHEET_ID` in both scripts. The first sheet's columns should be: Date received, Original message, Property type, Bedrooms, Location, Budget (KES), Rental or sale.
4. Run:

```powershell
python test_sheets.py   # signs you in, creates token.json, adds one sample row
python Main.py          # paste enquiries; type exit to stop
```

`client_secret.json` and `token.json` are git-ignored. Keep them private.

## Limits today

- Messages are pasted in by hand; there's no WhatsApp connection yet.
- No duplicate check or lead status, and the spreadsheet ID and model are set in code.
- `test_sheets.py` checks the Sheets connection, not extraction accuracy.

## Improvements I'd make next

- Turn the example messages in `Main.py` into a test set that scores extraction accuracy, run with a fake Gemini client in CI.
- Also capture the client's name and phone number, and flag repeat enquiries.
- Connect it to the WhatsApp Business API so enquiries land in the sheet as they arrive.
- Match each enquiry against the agent's listings and suggest the closest properties.
