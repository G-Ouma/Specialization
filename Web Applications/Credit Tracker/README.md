# Credit Tracker

**Look up how much a customer owes a hardware shop.**

Many Kenyan shops sell on credit and track it in a notebook. This small Flask app is a first step towards replacing that: type a customer's name and get their balance in KES. The data is a sample list in the code.

## What it shows

- A Flask JSON endpoint and a browser page that calls it
- Case-insensitive search with sensible answers for every outcome: one match returns the balance, none returns 404, several return 409 so the user can be more specific, and an empty search returns 400

## Run it

From this folder, with the shared environment active (see the [main README](../../README.md)):

```powershell
python -m pip install flask
python app.py
```

Open http://127.0.0.1:5000, or call the API directly: `/api/balance?customer=john`.

## Limits today

The customers and balances are hard-coded, can't be changed from the page, and there's no sign-in. It isn't for real customer data.

## Improvements I'd make next

- Store customers and transactions in SQLite, with pages to record a sale on credit and a payment.
- Show each customer's history and flag overdue balances.
- Add sign-in for the shop owner, and send an SMS reminder to customers who owe.
