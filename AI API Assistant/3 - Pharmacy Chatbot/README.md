# Pharmacy Chatbot

**Answers routine customer questions for a pharmacy, and knows when to say "please ask the pharmacist".**

A command-line chatbot for a sample pharmacy in Kisumu. Customers ask about opening hours, services and how prescriptions and repeat prescriptions work. The interesting part is the guardrails: in a health setting, what the assistant refuses to do matters as much as what it answers.

## What it shows

- A multi-turn Gemini chat session, so follow-up questions keep their context
- Guardrails in the system prompt: no diagnosis or treatment advice, no made-up stock or prices, no promised wait times, and uncertain medical questions go to staff
- Friendly messages when the service is down or a usage limit is hit

## Run it

With the shared environment active (see the [main README](../../README.md)) and `GEMINI_API_KEY` in the root `.env` (`GEMINI_MODEL` is optional; it defaults to `gemini-3.5-flash-lite`):

```powershell
python main.py   # type exit to stop
```

## Limits today

- The pharmacy's hours and services are sample details written into the prompt. Check them before any real use.
- It can't see stock, prices or patient records, and the chat is forgotten when the program closes.
- Error details print to the terminal, which is fine for debugging but not for customers.

## Improvements I'd make next

- Load the pharmacy's details from a config file so another pharmacy can use it without editing code.
- Add a set of tricky questions (dosage, "can I take X with Y") and check every answer refers to the pharmacist.
- Log errors to a file instead of the screen, and add a "talk to staff" handoff.
