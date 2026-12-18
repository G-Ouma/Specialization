# Python & AI/ML Projects

A portfolio of practical Python projects focused on automation, AI integration, data processing, APIs and web applications. The projects are organized by problem area and include setup instructions where applicable.

## Featured business and technical projects

| Project | What it demonstrates |
|---|---|
| [Daily Sales Reporter](Automation%20and%20Productivity/Sales%20Reporter/README.md) | A sellable Windows app: daily emailed sales reports, low-stock alerts, dashboard, installer and licensing. [Website](https://g-ouma.github.io/Specialization/) |
| [Research Brief Generator](Automation%20and%20Productivity/Research%20Brief%20Generator/README.md) | Research collection, AI-assisted analysis and automated PDF report generation |
| [PDF Q&A](Automation%20and%20Productivity/PDF%20Q%26A/README.md) | PDF text extraction, semantic retrieval and document question answering |
| [Football Scouting Intelligence](Football%20Scouting%20Intelligence/) | Player statistics, performance comparison and scouting analytics using FastAPI and PostgreSQL |
| [AI API Assistant](AI%20API%20Assistant/README.md) | AI-powered assistants built around practical user and business workflows |
| [Web Applications](Web%20Applications/README.md) | Python web applications and APIs |

## Repository areas

| Area | Projects |
|---|---|
| [APIs](APIs/README.md) | API Basics, Weather API, Travel Information API, Browser Country Lookup |
| [AI API Assistant](AI%20API%20Assistant/README.md) | Matatu Assistant, Property Inquiry Extractor, Pharmacy Chatbot, Tea Harvest Assistant, AI Proposal Assistant |
| [Web Applications](Web%20Applications/README.md) | Complaint Reply Assistant, Credit Tracker, Poultry Egg Production REST API |
| [Automation and Productivity](Automation%20and%20Productivity/README.md) | Daily Sales Reporter, Research Brief Generator, PDF Q&A, Legal Client File Sorter, Jobs Monitor |
| [Football Scouting Intelligence](Football%20Scouting%20Intelligence/) | Football player statistics and scouting application |

## Technical focus

- **Languages:** Python, JavaScript, SQL
- **Backend:** FastAPI, Flask, SQLAlchemy
- **Data processing:** pandas, NumPy, PostgreSQL
- **AI:** Google Gemini API, embeddings, retrieval-augmented question answering and AI-assisted content generation
- **Document workflows:** PyMuPDF, ReportLab
- **Tools:** Git, GitHub, VS Code

## Python environment

Most Python projects use one shared virtual environment at the repository root. Do not create a separate environment for every project.

### Windows PowerShell

Run these commands from the repository root:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If the root venv already exists, activate it instead of recreating it.

Some applications have their own dependency files or additional setup requirements. Follow the relevant project README before installing dependencies or running an application.

## Environment variables and credentials

1. Copy .env.example to .env in the repository root, if the example file is available.
2. Add the credentials required by the project you intend to run.
3. Keep .env, OAuth tokens, downloaded client secrets and API keys private.

Never commit real credentials or private client documents.

## Working with the projects

- Read the README inside a project folder before running it.
- Run commands from the working directory specified in that README.
- Check whether the project requires API credentials or external service setup.
- Treat sample records and hard-coded business information as demonstration data.
- Review AI-generated content and verify its sources before relying on it.

## Project status

This repository contains completed projects, prototypes and work in progress. Individual project READMEs describe implemented functionality, setup instructions and known limitations. Planned features should not be assumed to be available.

## Author

Gerald Ouma
