"""The brief as Markdown, for notes apps, wikis and GitHub."""
import re

from app.outline import DRAFT_NOTE, check_summary, long_date, sections, source_details, source_groups


def build_markdown(brief: dict) -> bytes:
    lines = [f"# {plain(brief['title'])}", f"*{long_date(brief['date'])}*", f"> {check_summary(brief['checks'])} {DRAFT_NOTE}"]
    for heading, blocks in sections(brief):
        lines.append(f"## {heading}")
        for kind, *parts in blocks:
            parts = [plain(part) for part in parts]
            if kind == "text":
                lines.append(parts[0])
            elif kind == "point":
                lines.append(f"- {parts[0]}")
            elif kind == "action":
                lines.append(f"- **{parts[0]}** {parts[1]}")
            elif kind == "flag":
                lines.append(f"- **{parts[2]}** ({parts[0]}) {parts[1]}")
            else:
                lines += [f"### {parts[0]}", parts[1], f"*{parts[2]}*"]
    for heading, group in source_groups(brief):
        lines.append(f"## {heading}")
        for source in group:
            url = source["url"].replace("(", "%28").replace(")", "%29").replace(" ", "%20")
            lines.append(f"{source['id']}. [{plain(source['title'])}]({url})  \n   {source_details(source, brief['date'])}")
    return ("\n\n".join(lines) + "\n").encode()


def plain(text: str) -> str:
    """Stop characters from web pages turning into formatting or HTML. Citations like [2] stay readable."""
    return re.sub(r"([\\`*_<>])", r"\\\1", text)
