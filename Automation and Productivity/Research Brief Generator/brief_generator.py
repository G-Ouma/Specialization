import re
from pathlib import Path
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, ListFlowable, ListItem, PageTemplate, Frame
from reportlab.platypus.tableofcontents import TableOfContents


def format_inline(text):
    text = escape(text)
    links = []

    def save_markdown_link(match):
        links.append(f'<link href="{match.group(2)}" color="blue">{match.group(1)}</link>')
        return f"LINKPLACEHOLDER{len(links) - 1}"

    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", save_markdown_link, text)
    text = re.sub(r"(?<![\"=])https?://[^\s<]+", lambda m: f'<link href="{m.group(0)}" color="blue">{m.group(0)}</link>', text)
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)

    for i, link in enumerate(links):
        text = text.replace(f"LINKPLACEHOLDER{i}", link)

    return text


class ResearchBriefDocTemplate(SimpleDocTemplate):

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name.startswith("ReportHeading"):
            level = int(flowable.style.name[-1]) - 1
            text = flowable.getPlainText()
            key = f"heading-{self.page}-{self.seq.nextf('heading')}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=False)
            self.notify("TOCEntry", (level, text, self.page, key))


def parse_summary(summary, styles):
    elements = []
    paragraph_lines = []
    bullet_items = []
    numbered_items = []
    in_references = False

    def flush_paragraph():
        if paragraph_lines:
            elements.append(Paragraph(format_inline(" ".join(paragraph_lines)), styles["ReportBody"]))
            elements.append(Spacer(1, 6))
            paragraph_lines.clear()

    def flush_lists():
        if bullet_items:
            if in_references:
                for item in bullet_items:
                    elements.append(Paragraph(format_inline(item), styles["Reference"]))
                    elements.append(Spacer(1, 6))
            else:
                elements.append(ListFlowable([ListItem(Paragraph(format_inline(item), styles["ReportBody"])) for item in bullet_items], bulletType="bullet", leftIndent=18))
                elements.append(Spacer(1, 6))
            bullet_items.clear()

        if numbered_items:
            elements.append(ListFlowable([ListItem(Paragraph(format_inline(item), styles["ReportBody"])) for item in numbered_items], bulletType="1", leftIndent=18))
            elements.append(Spacer(1, 6))
            numbered_items.clear()

    for line in summary.splitlines():
        line = line.strip()

        if not line or line in {"---", "***", "___"}:
            flush_paragraph()
            flush_lists()

        elif line.startswith("#"):
            flush_paragraph()
            flush_lists()
            level = min(len(line) - len(line.lstrip("#")), 3)
            heading = line.lstrip("#").strip()

            if heading.lower() in {"references", "7. references"} or heading.lower().endswith("references"):
                elements.append(PageBreak())
                in_references = True

            style = styles[f"ReportHeading{level}"]
            elements.append(Paragraph(format_inline(heading), style))
            elements.append(Spacer(1, 6))

        elif re.match(r"^[-*]\s+", line):
            flush_paragraph()
            numbered_items.clear()
            bullet_items.append(re.sub(r"^[-*]\s+", "", line))

        elif re.match(r"^\d+[.)]\s+", line):
            flush_paragraph()
            bullet_items.clear()
            numbered_items.append(re.sub(r"^\d+[.)]\s+", "", line))

        else:
            flush_lists()
            paragraph_lines.append(line)

    flush_paragraph()
    flush_lists()
    return elements


def add_page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Times-Roman", 12)
    canvas.drawRightString(doc.pagesize[0] - inch, doc.pagesize[1] - 0.5 * inch, str(doc.page))
    canvas.restoreState()


def generate_brief(topic, summary, output_path):
    if not topic.strip() or not summary.strip():
        raise ValueError("Topic and summary cannot be empty.")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = ResearchBriefDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=inch,
        leftMargin=inch,
        topMargin=inch,
        bottomMargin=inch
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="CoverTitle",
        fontName="Times-Bold",
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        textColor=colors.black
    ))

    styles.add(ParagraphStyle(
        name="ReportBody",
        fontName="Times-Roman",
        fontSize=12,
        leading=12,
        alignment=TA_LEFT,
        spaceAfter=6
    ))

    styles.add(ParagraphStyle(
        name="ReportHeading1",
        fontName="Times-Bold",
        fontSize=12,
        leading=18,
        alignment=TA_CENTER,
        textColor=colors.black,
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    ))

    styles.add(ParagraphStyle(
        name="ReportHeading2",
        fontName="Times-Bold",
        fontSize=12,
        leading=18,
        alignment=TA_LEFT,
        textColor=colors.black,
        spaceBefore=10,
        spaceAfter=6,
        keepWithNext=True
    ))

    styles.add(ParagraphStyle(
        name="ReportHeading3",
        fontName="Times-Bold",
        fontSize=12,
        leading=18,
        alignment=TA_LEFT,
        textColor=colors.black,
        spaceBefore=8,
        spaceAfter=6,
        keepWithNext=True
    ))

    styles.add(ParagraphStyle(
        name="Reference",
        fontName="Times-Roman",
        fontSize=12,
        leading=12,
        leftIndent=0.5 * inch,
        firstLineIndent=-0.5 * inch,
        spaceAfter=6
    ))

    styles.add(ParagraphStyle(
        name="TOCTitle",
        fontName="Times-Bold",
        fontSize=14,
        leading=21,
        alignment=TA_CENTER,
        textColor=colors.black,
        spaceAfter=18
    ))

    styles.add(ParagraphStyle(
        name="TOCHeading1",
        fontName="Times-Roman",
        fontSize=11,
        leading=16,
        leftIndent=0,
        firstLineIndent=0
    ))

    styles.add(ParagraphStyle(
        name="TOCHeading2",
        fontName="Times-Roman",
        fontSize=11,
        leading=16,
        leftIndent=18,
        firstLineIndent=0
    ))

    toc = TableOfContents()
    toc.levelStyles = [styles["TOCHeading1"], styles["TOCHeading2"]]
    toc.dotsMinLevel = 0

    story = [
        Spacer(1, 2.2 * inch),
        Paragraph("RESEARCH BRIEF", styles["CoverTitle"]),
        Spacer(1, 0.5 * inch),
        Paragraph(format_inline(topic), styles["CoverTitle"]),
        Spacer(1, 0.5 * inch),
        Paragraph(f"Generated on {datetime.now().strftime('%d %B %Y')}", styles["ReportBody"]),
        PageBreak(),
        Paragraph("Table of Contents", styles["TOCTitle"]),
        toc,
        PageBreak()
    ]

    story.extend(parse_summary(summary, styles))
    doc.multiBuild(story, onFirstPage=add_page_number, onLaterPages=add_page_number)

    return output_path