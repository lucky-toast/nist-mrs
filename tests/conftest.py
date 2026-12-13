from pathlib import Path

import pytest

SPECS = Path(__file__).resolve().parent.parent / "specs"


@pytest.fixture(scope="session")
def quirks_html() -> str:
    return (SPECS / "quirks" / "source" / "quirks.html").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def quirks_partials() -> Path:
    return SPECS / "quirks" / "mrs"


SPEC_NAMES = sorted(path.name for path in SPECS.iterdir() if (path / "mrs").is_dir())


def source_html(name: str) -> str:
    return (SPECS / name / "source" / f"{name}.html").read_text(encoding="utf-8")


def partials(name: str) -> Path:
    return SPECS / name / "mrs"


def has_known_gaps(name: str) -> bool:
    return (SPECS / name / "KNOWN_GAPS.md").exists()
