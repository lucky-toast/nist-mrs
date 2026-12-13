from pathlib import Path

import pytest

SPECS = Path(__file__).resolve().parent.parent / "specs"


@pytest.fixture(scope="session")
def quirks_html() -> str:
    return (SPECS / "quirks" / "source" / "quirks.html").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def quirks_partials() -> Path:
    return SPECS / "quirks" / "mrs"
