# Research Brief Generator

A Python workflow that turns a research topic into a structured analysis and a professionally formatted PDF brief.

It combines web research, generative AI and PDF document generation to reduce the manual work involved in gathering sources, organizing findings and preparing a report.

## What it does

1. Accepts a research topic from the command line.
2. Searches for relevant material using Tavily.
3. Collects up to five search results using advanced search.
4. Uses Google Gemini to synthesize the collected material into a structured research analysis.
5. Converts the analysis into a formatted PDF using ReportLab.
6. Saves the generated brief in the project's `output/` directory.

Research and AI analysis results are cached locally to avoid repeating the same work unnecessarily. The AI analysis cache can be refreshed when the underlying research changes or a new analysis is required.

## Generated brief

The PDF generator supports:

- A cover page with the research topic and generation date.
- Structured report headings and body paragraphs.
- A clickable table of contents.
- Clickable source hyperlinks.
- A dedicated references section.
- Page numbers in the header area.
- A4 page layout with one-inch margins.
- Times-style typography and defined heading/body spacing.

The generated file is saved as:

```text
output/research_brief.pdf
```

## Research analysis structure

Gemini is prompted to organize the analysis into these sections:

1. Executive Summary
2. Background and Context
3. Key Findings
4. Analysis and Implications
5. Limitations and Research Gaps
6. Recommendations
7. References

The prompt instructs the model not to invent facts, statistics or references, and to identify conflicting or insufficient evidence. AI-generated findings and references should still be checked against the original sources before the brief is used for professional or academic decisions.

## Example run

From the project directory:

```powershell
python main.py
```

Enter a topic when prompted, for example:

```text
Enter your research topic: The impact of artificial intelligence on structural engineering
```

The program then runs the research, analysis and PDF-generation stages. The completed PDF is written to `output/research_brief.pdf`.

## Project structure

```text
Research Brief Generator/
├── main.py
├── researcher.py
├── ai_summarizer.py
├── brief_generator.py
├── requirements.txt
├── README.md
├── tests/
├── cache/
└── output/
```

| File | Responsibility |
|---|---|
| `main.py` | Runs the complete workflow |
| `researcher.py` | Retrieves research results from Tavily and caches them |
| `ai_summarizer.py` | Generates and caches the Gemini research analysis |
| `brief_generator.py` | Formats the analysis and creates the PDF |
| `tests/` | Automated tests for PDF generation and input validation |
| `cache/` | Local research and AI-analysis caches |
| `output/` | Generated PDF briefs |

## Setup

This project uses the shared virtual environment at the root of the Specialization repository.

From the repository root in PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
cd "Automation and Productivity\Research Brief Generator"
pip install -r requirements.txt
```

## API configuration

The workflow requires API keys for Tavily and Google Gemini.

Add these variables to the repository root `.env` file:

```env
TAVILY_API_KEY=your_tavily_api_key
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_gemini_model
```

The application reads the model name from `GEMINI_MODEL`. The embedding and answer-generation configuration used by other projects should not be assumed to apply here.

Keep API keys private. Do not commit the root `.env` file or local cache contents.

## Run tests

From the project directory:

```powershell
pytest -v
```

## Technologies

- Python
- Tavily Python SDK for web research
- Google Gemini API for AI-assisted analysis
- ReportLab for PDF generation
- python-dotenv for environment configuration
- pytest for automated tests

## Current scope and limitations

- The workflow is command-line based; it does not currently provide a web interface.
- It retrieves up to five search results for a topic.
- Research and AI analysis are cached locally.
- Reference formatting uses metadata available from retrieved sources. It should not be described as fully APA 7 compliant because complete bibliographic details may not be available.
- AI-generated analysis requires human review and source verification before publication or professional use.

---

**Project status:** Research retrieval, AI analysis, PDF generation and automated tests implemented.


## Sample Output

**Cover Page**

![Research brief cover page](screenshots/research-brief-cover.png)

**Executive Summary**

![Research brief executive summary](screenshots/research-brief-content.png)
