# Browser Country Lookup

A single web page: type a country, press Enter, and see its flag, capital, region and population. It calls the REST Countries API straight from the browser with JavaScript.

## Run it

Open `day4_fetch.html` in a browser. No server or install needed.

## What I practised

`fetch()` with `async/await`, encoding user input for a URL, checking `response.ok`, and updating the page from JSON.

## A security lesson

The page contains a demo authorisation value. That's fine here, but it taught me why a real secret must never go in browser code: anyone can open the developer tools and read it. A real app would make the call from a backend.

## Improvements I'd make next

- Build the result with `textContent` instead of `innerHTML`, and give a friendlier message when no country matches.
- Suggest country names as the user types.
- Move the request behind a tiny FastAPI endpoint so no key is ever sent to the browser.
