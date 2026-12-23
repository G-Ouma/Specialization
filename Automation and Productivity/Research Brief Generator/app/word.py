"""The brief as a Word document, for people who want to edit it."""
from io import BytesIO

from docx import Document
from docx.enum.dml import MSO_THEME_COLOR
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from app.outline import DRAFT_NOTE, check_summary, long_date, sections, source_details, source_groups

ACCENT, MUTED = RGBColor(0x0B, 0x6E, 0x6E), RGBColor(0x5D, 0x6B, 0x7A)


def build_word(brief: dict) -> bytes:
    document = Document()
    set_styles(document)

    document.add_heading(brief["title"], 0)
    small(document, f"Research brief · {long_date(brief['date'])}")
    small(document, f"{check_summary(brief['checks'])} {DRAFT_NOTE}")

    for heading, blocks in sections(brief):
        document.add_heading(heading, 1)
        for block in blocks:
            add_block(document, block)
    for heading, group in source_groups(brief):
        document.add_heading(heading, 1)
        for source in group:
            paragraph = document.add_paragraph(f"{source['id']}. ")
            paragraph.paragraph_format.space_after = Pt(0)
            add_link(paragraph, source["title"], source["url"])
            small(document, source_details(source, brief["date"]))

    target = BytesIO()
    document.save(target)
    return target.getvalue()


def set_styles(document) -> None:
    normal = document.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(11)
    normal.paragraph_format.space_after = Pt(8)
    for name in ("Title", "Heading 1", "Heading 2"):
        font = document.styles[name].font
        font.name = "Calibri"
        font.color.rgb = ACCENT if name == "Heading 1" else RGBColor(0x1D, 0x27, 0x33)
        # Word's heading styles name a theme font, which would win over Calibri
        fonts = document.styles[name].element.rPr.rFonts
        for key in [key for key in fonts.attrib if key.endswith("Theme")]:
            del fonts.attrib[key]


def add_block(document, block: tuple) -> None:
    kind, *parts = block
    if kind == "text":
        document.add_paragraph(parts[0])
    elif kind == "point":
        document.add_paragraph(parts[0], style="List Bullet")
    elif kind == "action":
        paragraph = document.add_paragraph(style="List Bullet")
        paragraph.add_run(parts[0]).bold = True
        paragraph.add_run(f" {parts[1]}")
    elif kind == "flag":
        section, sentence, problem = parts
        document.add_paragraph().add_run(f"{problem} ({section})").bold = True
        document.add_paragraph(sentence)
    else:
        heading, text, support = parts
        document.add_heading(heading, 2)
        for part in text.split("\n\n"):
            document.add_paragraph(part)
        small(document, support)


def small(document, text: str) -> None:
    run = document.add_paragraph().add_run(text)
    run.font.size, run.font.color.rgb = Pt(9.5), MUTED


def add_link(paragraph, text: str, url: str) -> None:
    """python-docx has no call for links, so this adds the XML Word expects."""
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
    run = paragraph.add_run(text)
    run.font.underline, run.font.color.theme_color = True, MSO_THEME_COLOR.HYPERLINK
    link.append(run._r)
    paragraph._p.append(link)
