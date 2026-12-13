import json
from collections import Counter
from dataclasses import dataclass
from functools import cache
from importlib import resources

from jsonschema import Draft202012Validator, FormatChecker

from mrs.source import SourceSpec, normalize


@dataclass(frozen=True)
class Violation:
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


@cache
def schema() -> dict:
    return json.loads(resources.files("mrs.schema").joinpath("mrs.schema.json").read_text(encoding="utf-8"))


def friendly_path(document: dict, path) -> str:
    steps = list(path)
    if len(steps) >= 2 and steps[0] in ("requirements", "concepts") and isinstance(steps[1], int):
        record = document[steps[0]][steps[1]]
        label = f"{steps[0][:-1]} {record.get('id', steps[1])}" if isinstance(record, dict) else f"{steps[0]}[{steps[1]}]"
        return " › ".join([label, *map(str, steps[2:])])
    return " › ".join(map(str, steps)) or "document"


def validate(document: dict) -> list[Violation]:
    validator = Draft202012Validator(schema(), format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(document), key=lambda error: (len(error.absolute_path), list(map(str, error.absolute_path))))
    return [Violation(friendly_path(document, error.absolute_path), error.message[:240]) for error in errors]


def check_integrity(document: dict) -> list[Violation]:
    violations = []
    for kind in ("concepts", "requirements"):
        for identifier, count in Counter(record["id"] for record in document[kind]).items():
            if count > 1:
                violations.append(Violation(f"{kind[:-1]} {identifier}", f"id is used {count} times"))
    concepts = {concept["id"] for concept in document["concepts"]}
    classes = {entry["id"] for entry in document["conformanceClasses"]}
    for requirement in document["requirements"]:
        label = f"requirement {requirement['id']}"
        if requirement["subject"] not in concepts:
            violations.append(Violation(label, f"subject {requirement['subject']!r} is not a defined concept"))
        if requirement["conformanceClass"] not in classes:
            violations.append(Violation(label, f"conformance class {requirement['conformanceClass']!r} is not defined"))
    return violations


def check_traceability(document: dict, source: SourceSpec) -> list[Violation]:
    violations = []
    for concept in document["concepts"]:
        anchors = [concept["anchor"], *(item["anchor"] for key in ("fields", "values", "members") for item in concept.get(key, []) if "anchor" in item)]
        violations.extend(Violation(f"concept {concept['id']}", f"anchor #{anchor} is not in the spec") for anchor in anchors if anchor not in source.ids)
    for requirement in document["requirements"]:
        label = f"requirement {requirement['id']}"
        section = source.sections.get(requirement["section"])
        if section is None:
            violations.append(Violation(label, f"section #{requirement['section']} is not in the spec"))
            continue
        for position, citation in enumerate(requirement["sources"], start=1):
            if "anchor" in citation and citation["anchor"] not in source.ids:
                violations.append(Violation(f"{label} › source {position}", f"anchor #{citation['anchor']} is not in the spec"))
            if normalize(citation["quote"]) not in section.text:
                violations.append(Violation(f"{label} › source {position}", f"quote is not in section {section.number} {section.title}: {citation['quote'][:80]!r}"))
    return violations
