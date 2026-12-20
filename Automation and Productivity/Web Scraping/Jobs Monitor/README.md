# Web Scraping Practice (Jobs Monitor groundwork)

**A scraper that walks every page of a site and saves what it finds to a spreadsheet-ready CSV.**

The idea behind this project is a jobs monitor for HR managers in Nairobi: track what competitors advertise (roles, skills, salary ranges) over time. Before pointing a scraper at a real jobs board, I practised the techniques on [Quotes to Scrape](https://quotes.toscrape.com/), a site built for learning to scrape. So today this collects quotes, not jobs.

## What it does

- Requests each page with `requests` and parses it with BeautifulSoup
- Pulls four fields from every listing: the quote, author, tags and source page
- Follows pages until one fails or comes back empty, collecting all 100 quotes across 10 pages
- Writes `scraped_quotes.csv` in UTF-8 with a BOM, so Excel opens it with the characters intact

## Run it

With the shared environment active (see the [main README](../../../README.md)), from this folder:

```powershell
pip install -r requirements.txt
python scraper.py
```

Each run replaces `scraped_quotes.csv`.

## From practice to a real jobs monitor

The same loop works for job listings once the selectors change, for example `div.job-listing`, `h2.job-title`, `span.company`, `span.location`, `span.salary`. A useful monitor would also need:

1. **History, not snapshots.** Store listings in SQLite with the job URL as a key, plus first-seen and last-seen dates, so new, changed and removed adverts show up.
2. **Analysis.** pandas to count the most requested skills, salary ranges by role and hiring activity by company.
3. **A schedule and a report.** Run daily and email a weekly summary, as the [Sales Reporter](../../Sales%20Reporter/README.md) does for sales.

## Scraping responsibly

Before scraping any real site I'd check:

- **Permission.** The site's terms of service and `robots.txt`, and whether it offers an API instead. Public doesn't mean free to collect.
- **Load.** Pause between requests, set a timeout, and never get around logins, CAPTCHAs or rate limits.
- **Personal data.** Kenya's [Data Protection Act, 2019](https://www.odpc.go.ke/data-protection-laws-kenya/) applies to anything personal, such as a recruiter's name or phone number. Collect only what's needed, and keep job facts and links rather than copying whole adverts.
- **Access.** Stay within what's permitted. The [Computer Misuse and Cybercrimes Act, 2018](https://new.kenyalaw.org/akn/ke/act/2018/5/eng%402018-05-18/source) covers unauthorised access.

## Improvements I'd make next

- Add a timeout, a polite delay between pages and a clear message when a request fails.
- Move the parsing into a function and test it against saved HTML pages, so tests don't hit the site.
- Find a jobs source that permits collection (or offers an API) and build the SQLite history and weekly summary above.
