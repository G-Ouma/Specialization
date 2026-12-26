from io import BytesIO

from docx import Document
from pypdf import PdfReader

from app.export import FORMATS
from app.markdown import build_markdown
from app.outline import check_summary, file_name, support
from app.pdf import build_pdf
from app.word import build_word


def test_pdf_has_contents_text_and_working_source_links(brief):
    brief["findings"][0]["text"] += " Wanjikũ & Ngũgĩ <agree> costs are ≤ 5 [2]."
    reader = PdfReader(BytesIO(build_pdf(brief)))
    text = "\n".join(page.extract_text() for page in reader.pages)
    for expected in ("Contents", "The programme is large", "Wanjikũ & Ngũgĩ <agree>", "Draws on 2 websites", "Also found, not cited"):
        assert expected in text
    links = [note.get_object().get("/A", {}).get("/URI") for page in reader.pages for note in page.get("/Annots") or []]
    assert "https://example.org/study?a=1&b=(2)" in links
    assert reader.metadata.title == "Mini-grids in Kenya"


def test_a_very_long_brief_still_builds(brief):
    brief["title"] = "A very long title about many things " * 6
    brief["findings"] = [{"heading": f"Finding {n} " + "word " * 12, "text": "Long text [1]. " * 150, "sites": 1} for n in range(20)]
    assert len(PdfReader(BytesIO(build_pdf(brief))).pages) > 10


def test_word_has_the_sections_and_links(brief):
    document = Document(BytesIO(build_word(brief)))
    assert [p.text for p in document.paragraphs if p.style.name == "Heading 1"] == [
        "Summary", "Background", "Findings", "What this means", "Recommendations", "What the sources don't answer", "Sources", "Also found, not cited",
    ]
    assert "https://energy.go.ke/report" in [rel.target_ref for rel in document.part.rels.values() if rel.is_external]


def test_markdown_escapes_what_came_from_web_pages(brief):
    brief["sources"][0]["title"] = "<img src=x> *Report*"
    text = build_markdown(brief).decode()
    assert "[\\<img src=x\\> \\*Report\\*](https://energy.go.ke/report)" in text
    assert "https://example.org/study?a=1&b=%282%29" in text
    assert "Kenya plans 113 mini-grids [1]." in text


def test_sentences_that_failed_the_check_are_in_every_format(brief):
    brief["checks"]["left"] = [{"section": "Summary", "sentence": "Kenya plans 113 mini-grids [1].", "problem": "The figure is odd."}]
    assert "The figure is odd." in "".join(page.extract_text() for page in PdfReader(BytesIO(build_pdf(brief))).pages)
    assert "The figure is odd. (Summary)" in [p.text for p in Document(BytesIO(build_word(brief))).paragraphs]
    assert "The figure is odd." in build_markdown(brief).decode()
    assert "1 sentence still needs your own check." in check_summary(brief["checks"])


def test_a_finding_keeps_its_last_line_on_the_same_page(brief):
    finding = {"heading": "A finding", "text": "Some evidence that runs over a few lines of the page [1]. " * 5, "sites": 1}
    for count in range(3, 12):
        brief["findings"] = [finding] * count
        for page in PdfReader(BytesIO(build_pdf(brief))).pages[1:]:
            lines = page.extract_text().splitlines()
            assert not any(line.startswith("Draws on") for line in lines[:3])


def test_headings_are_never_the_last_line_of_a_page(brief):
    headings = {"Summary", "Background", "Findings", "What this means", "Recommendations", "What the sources don't answer", "Sources"}
    for length in range(20, 90):
        brief["implications"] = "Some words that fill the page. " * length
        for page in PdfReader(BytesIO(build_pdf(brief))).pages[1:]:
            assert page.extract_text().strip().splitlines()[-1].strip() not in headings


def test_pages_left_out_are_named(brief):
    brief["checks"]["left_out"] = [{"site": "casino.com", "title": "T", "url": "https://casino.com", "reason": "A betting site"}]
    assert "1 page was left out as unreliable or off the topic." in check_summary(brief["checks"])
    assert "casino.com (A betting site)." in build_markdown(brief).decode()


def test_the_contents_never_run_past_the_cover(brief):
    for count in range(3, 14):
        brief["findings"] = [{"heading": f"Finding number {number}", "text": "Evidence [1].", "sites": 1} for number in range(count)]
        brief["checks"]["left"] = [{"section": "Summary", "sentence": "Kenya plans 113 [1].", "problem": "Odd."}]
        second_page = PdfReader(BytesIO(build_pdf(brief))).pages[1].extract_text()
        assert "Kenya plans 113 mini-grids" in second_page


def test_a_finding_says_when_only_sellers_back_it():
    assert support({"sites": 2}) == "Draws on 2 websites"
    assert support({"sites": 2, "sellers": 2}) == "Draws on 2 websites, all of them companies selling in this field"
    assert support({"sites": 3, "sellers": 1}) == "Draws on 3 websites, 1 of them a company selling in this field"
    assert support({"sites": 1, "sellers": 1}) == "Draws on 1 website only, a company selling in this field"


def test_file_names_are_safe(brief):
    assert file_name(brief, "pdf") == "mini-grids-in-kenya-2026-12-23.pdf"
    assert file_name({**brief, "topic": "../../¿?"}, "pdf") == "research-brief-2026-12-23.pdf"
    assert set(FORMATS) == {"pdf", "word", "markdown"}
