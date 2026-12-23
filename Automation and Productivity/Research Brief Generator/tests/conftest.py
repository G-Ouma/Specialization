import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import config


@pytest.fixture(autouse=True)
def safe_setup(tmp_path, monkeypatch):
    """Tests never touch real keys, the real database or the internet."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    for key in config.REQUIRED_KEYS:
        monkeypatch.setenv(key, "test")
    for name in ("RENDER", "APP_PASSWORD", "BRIEFS_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def sources():
    return [
        {"id": 1, "title": "Energy report", "url": "https://energy.go.ke/report", "site": "energy.go.ke", "kind": "Government",
         "published": "2025-06-01", "text": "The Sh9.4 billion project will build 113 mini-grids and connect about 60,000 households."},
        {"id": 2, "title": "Income study", "url": "https://example.org/study?a=1&b=(2)", "site": "example.org", "kind": "",
         "published": "", "text": "Median income rose by 45.2 percent. One farmer said \"the lights changed how we work at night\"."},
        {"id": 3, "title": "Unused page", "url": "https://other.com/x", "site": "other.com", "kind": "",
         "published": "", "text": "Background reading about solar."},
    ]


@pytest.fixture
def draft():
    return {
        "title": "Mini-grids in Kenya", "summary": "Kenya plans 113 mini-grids [1].", "background": "Income rose 45.2% [2].",
        "findings": [{"heading": "The programme is large", "text": "It will connect 60,000 households [1]. Income rose 45.2% [2]."}],
        "disagreements": [], "implications": "Funding looks reasonable.", "gaps": ["Tariffs aren't covered."],
        "recommendations": [{"action": "Visit a site.", "reason": "The study is small."}],
    }


@pytest.fixture
def brief(draft, sources):
    return {
        "topic": "Mini-grids in Kenya", "date": "2026-12-23", "options": {}, **draft,
        "findings": [{**draft["findings"][0], "sites": 2}], "questions_researched": ["How many are there?"],
        "sources": [{**source, "cited": source["id"] != 3} for source in sources],
        "checks": {"claims": 4, "corrected": 1, "reviewed": True, "left": []},
    }
