import json
import re
from dataclasses import dataclass
from pathlib import Path

SINGLE_PARTS = {
    "spec.json": ("mrsVersion", "spec"),
    "presentation.json": ("presentation",),
    "cross-references.json": ("crossReferences",),
    "bibliography.json": ("bibliography",),
    "requirements.json": ("requirements",),
    "annotations.json": ("annotations",),
}
SECTIONS_DIRECTORY = "sections"


@dataclass(frozen=True)
class CombineEvent:
    path: Path
    summary: str


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def section_filename(position: int, section: dict) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", section["id"]).strip("-")
    return f"{position:02d}-{slug}.json"


def split(document: dict, directory: Path) -> list[Path]:
    written = []
    for filename, keys in SINGLE_PARTS.items():
        present = {key: document[key] for key in keys if key in document}
        if present:
            write_json(directory / filename, present)
            written.append(directory / filename)
    sections_directory = directory / SECTIONS_DIRECTORY
    for stale in sections_directory.glob("*.json"):
        stale.unlink()
    for position, section in enumerate(document["sections"], start=1):
        path = sections_directory / section_filename(position, section)
        write_json(path, section)
        written.append(path)
    return written


def combine(directory: Path, on_event=lambda event: None) -> dict:
    document: dict = {}
    for filename in SINGLE_PARTS:
        path = directory / filename
        if not path.exists():
            continue
        part = read_json(path)
        document.update(part)
        on_event(CombineEvent(path, ", ".join(f"{key} ({_describe(value)})" for key, value in part.items())))
    document["sections"] = []
    for path in sorted((directory / SECTIONS_DIRECTORY).glob("*.json")):
        section = read_json(path)
        document["sections"].append(section)
        on_event(CombineEvent(path, f"section {section.get('number') or section.get('id')}"))
    return document


def _describe(value) -> str:
    if isinstance(value, list):
        return f"{len(value)} entries"
    if isinstance(value, dict):
        return f"{len(value)} keys"
    return str(value)
