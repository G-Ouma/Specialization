import pytest
from brief_generator import generate_brief


def test_generate_brief_creates_pdf(tmp_path):
    output_path = tmp_path / "test_brief.pdf"
    summary = "# Executive Summary\n\nAI is transforming structural engineering."

    result = generate_brief("AI in Structural Engineering", summary, output_path)

    assert result.exists()
    assert result.read_bytes().startswith(b"%PDF")


def test_generate_brief_rejects_empty_topic(tmp_path):
    with pytest.raises(ValueError):
        generate_brief("", "Some research findings", tmp_path / "test.pdf")


def test_generate_brief_rejects_empty_summary(tmp_path):
    with pytest.raises(ValueError):
        generate_brief("AI in Structural Engineering", "", tmp_path / "test.pdf")
