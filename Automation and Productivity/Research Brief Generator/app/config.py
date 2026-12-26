"""Settings: API keys, where data is kept, and what each depth means."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("RESEARCH_BRIEF_DATA_DIR") or PROJECT_DIR / "data")
OUTPUT_DIR = PROJECT_DIR / "output"

REQUIRED_KEYS = ("TAVILY_API_KEY", "GEMINI_API_KEY", "GEMINI_MODEL")


class BriefError(Exception):
    """Something went wrong that the user can understand and act on. The message is shown as it is."""


@dataclass(frozen=True)
class Depth:
    name: str
    searches: int       # planned searches in the first round
    extra_searches: int  # second round, aimed at what the first round missed
    update_searches: int  # has anything the sources say been overtaken by newer events?
    sources: int        # most sources the brief may use

    @property
    def credits(self) -> int:
        """Most Tavily credits a brief can use: an advanced search costs 2."""
        return (self.searches + self.extra_searches + self.update_searches) * 2


DEPTHS = {
    "quick": Depth("Quick", searches=2, extra_searches=0, update_searches=1, sources=6),
    "standard": Depth("Standard", searches=4, extra_searches=0, update_searches=2, sources=12),
    "deep": Depth("Deep", searches=6, extra_searches=3, update_searches=2, sources=20),
}


def missing_keys() -> list[str]:
    return [key for key in REQUIRED_KEYS if not (os.getenv(key) or "").strip()]


def settings_place() -> str:
    """Where the owner changes a key, for messages."""
    return "in Render, under Environment" if os.getenv("RENDER") else "in the .env file in the repository root"


def missing_keys_message() -> str:
    missing = missing_keys()
    return f"Set {', '.join(missing)} {settings_place()}, then restart the app." if missing else ""


def require_keys() -> None:
    if missing_keys():
        raise BriefError(missing_keys_message())
