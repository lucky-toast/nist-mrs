import json
from dataclasses import dataclass
from pathlib import Path

MRS_VERSION = "1.0.0"
HEADER = "spec.json"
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


def section_paths(directory: Path) -> list[Path]:
    return sorted((directory / SECTIONS_DIRECTORY).glob("*.json"))


def combine(directory: Path, on_event=lambda event: None) -> dict:
    header = read_json(directory / HEADER)
    document = {
        "mrsVersion": MRS_VERSION,
        "spec": header["spec"],
        "conformanceClasses": header["conformanceClasses"],
        "concepts": [],
        "requirements": [],
    }
    on_event(CombineEvent(directory / HEADER, f"{len(header['conformanceClasses'])} conformance classes"))
    for path in section_paths(directory):
        part = read_json(path)
        concepts = part.get("concepts", [])
        requirements = [{"section": part["section"], **requirement} for requirement in part.get("requirements", [])]
        document["concepts"].extend(concepts)
        document["requirements"].extend(requirements)
        on_event(CombineEvent(path, f"{len(concepts)} concepts, {len(requirements)} requirements"))
    return document
