"""The formats a brief can be saved in."""
from app.markdown import build_markdown
from app.pdf import build_pdf
from app.word import build_word

FORMATS = {
    "pdf": ("pdf", "application/pdf", build_pdf),
    "word": ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", build_word),
    "markdown": ("md", "text/markdown; charset=utf-8", build_markdown),
}
