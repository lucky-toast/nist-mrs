from functools import cache
from pathlib import Path

from mrs.partials import combine
from mrs.source import SourceSpec

SPECS = Path(__file__).resolve().parent.parent / "specs"
SPEC_NAMES = sorted(path.name for path in SPECS.iterdir() if (path / "mrs").is_dir())


@cache
def source(name: str) -> SourceSpec:
    return SourceSpec.parse((SPECS / name / "source" / f"{name}.html").read_text(encoding="utf-8"))


def document(name: str) -> dict:
    return combine(SPECS / name / "mrs")
