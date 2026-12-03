### Professional Research Brief Generation

The project generates professionally formatted PDF research briefs using ReportLab.

**Implemented features:**
- Cover page displaying the research topic and generation date.
- AI-generated research analysis with structured headings and paragraphs.
- Clickable table of contents linking to report sections.
- Clickable hyperlinks in the report.
- Dedicated References page.
- Hanging-indent reference formatting.
- Times New Roman, 12 pt typography.
- Single-spaced body text and 1.5-spaced headings.
- Bold, black headings.
- APA-inspired page layout with one-inch margins.
- Page numbers positioned in the top-right header margin.

**PDF generation workflow:**

1. Tavily retrieves relevant research sources.
2. Gemini generates a structured research analysis.
3. ReportLab converts the analysis into a formatted PDF.
4. The generated report is saved in the `output/` directory.

**Automated testing:**

Pytest is used to validate PDF generation and input validation.

Run the test suite using:

```powershell
pytest -v
```

**Current limitation:** Reference formatting uses available source metadata. Complete APA 7th edition referencing requires additional bibliographic metadata, such as authors and publication dates, where available.