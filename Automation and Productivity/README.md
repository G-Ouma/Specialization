# Automation and Productivity

This area contains practical Python projects that automate repetitive work, process documents and generate useful business outputs.

## Projects

| Project | Description | Documentation |
|---|---|---|
| Sales Reporter | Windows app for small shops: turns an Excel or CSV sales file into a daily emailed report with low-stock alerts, a dashboard and PDF export; ships with an installer, free trial and licence keys | [Sales Reporter README](Sales%20Reporter/README.md) |
| Research Brief Generator | Collects research sources, generates an AI-assisted analysis with Google Gemini and produces a professionally formatted PDF brief | [Research Brief Generator README](Research%20Brief%20Generator/README.md) |
| PDF Q&A | Extracts and chunks PDF text, retrieves relevant passages using Gemini embeddings and answers questions with page references | [PDF Q&A README](PDF%20Q&A/README.md) |
| File Automation — Legal Client File Sorter | Organizes files in a target folder into categories based on file extension and records moves in a log | [File Automation README](File%20Automation/README.md) |
| Web Scraping — Jobs Monitor | Collects information from websites and stores captured results in CSV format | [Jobs Monitor README](Web%20Scraping/Jobs%20Monitor/README.md) |

## Business applications

- Automating sales summaries and inventory alerts for small businesses.
- Turning research into structured reports without manually formatting every document.
- Finding information in long PDF documents through natural-language questions.
- Automating repetitive file organization.
- Collecting information from websites for further review and analysis.

## Technologies explored

- Python and pandas
- Google Gemini API
- Tavily research search
- Gmail SMTP and email.message
- PyMuPDF and ReportLab
- NumPy and scikit-learn
- Web scraping and CSV processing

## Shared Python setup

The projects use Python. Some projects have their own requirements.txt; follow each project README for installation, configuration and execution instructions.

For the repository's shared Python environment, see the [main README](../README.md).

## Before running a project

- Read its project-specific README.
- Configure required API credentials in the root .env file or project-specific configuration as documented.
- Keep API keys, email credentials, downloaded documents, caches and generated private reports out of version control.
- Treat AI-generated research as a draft that requires source checking and human review.
