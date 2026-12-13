import json
from dataclasses import dataclass
from functools import cache
from importlib import resources

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError, best_match

from mrs.document import plain_text


@dataclass(frozen=True)
class Violation:
    friendly_path: str
    message: str

    def __str__(self) -> str:
        return f"{self.friendly_path}: {self.message}"


@cache
def schema(name: str = "mrs.schema.json") -> dict:
    return json.loads(resources.files("mrs.schema").joinpath(name).read_text(encoding="utf-8"))


def validator(name: str = "mrs.schema.json") -> Draft202012Validator:
    return Draft202012Validator(schema(name), format_checker=FormatChecker())


def validate_model(model: dict) -> list[Violation]:
    errors = sorted(validator("requirements.schema.json").iter_errors(model), key=lambda error: list(error.absolute_path))
    return [Violation("/".join(str(step) for step in error.absolute_path) or "model", error.message[:200]) for error in errors]


def friendly_path(document, path) -> str:
    labels = []
    node = document
    owner = None
    parent_key = None
    for step in path:
        if isinstance(node, dict):
            owner = node
        node = node[step]
        if isinstance(step, int):
            labels.append(_label_item(parent_key, step, node, owner))
        elif step not in ("sections", "content", "items", "bibliography", "crossReferences", "requirements"):
            labels.append(step)
        parent_key = step
    return " › ".join(labels) or "document"


def _holds_blocks(owner) -> bool:
    return isinstance(owner, dict) and owner.get("kind") in (None, "container")


def _label_item(collection: str | None, position: int, node, owner=None) -> str:
    if collection == "sections" and isinstance(node, dict):
        number = node.get("number")
        title = plain_text(node.get("title", []))
        return f"Section {number} {title}" if number else f"Section “{title or node.get('id')}”"
    if collection == "content" and _holds_blocks(owner):
        kind = node.get("kind", "unknown") if isinstance(node, dict) else "text"
        return f"block {position + 1} ({kind})"
    if collection == "content":
        kind = node.get("kind", "unknown") if isinstance(node, dict) else "text"
        return f"inline {position + 1} ({kind})"
    if collection == "bibliography" and isinstance(node, dict):
        return f"Bibliography [{node.get('key', position)}]"
    if collection == "crossReferences" and isinstance(node, dict):
        return f"Cross-reference “{node.get('term', position)}”"
    if collection == "requirements" and isinstance(node, dict):
        return f"Requirement {node.get('id', position)}"
    if collection == "items":
        return f"item {position + 1}"
    return f"{collection}[{position}]"


def _violation(document: dict, error: ValidationError) -> Violation:
    return Violation(friendly_path(document, error.absolute_path), error.message)


def validate(document: dict) -> list[Violation]:
    errors = list(validator().iter_errors(document))
    if not errors:
        return []
    most_relevant = best_match(errors)
    others = [error for error in errors if error is not most_relevant]
    return [_violation(document, most_relevant)] + [_violation(document, error) for error in others]


def check_references(document: dict) -> list[Violation]:
    from mrs.document import MrsDocument, iter_inline

    mrs = MrsDocument(document)
    known_sections = {section.id for section in mrs.walk()}
    known_biblio = {entry["key"].lower() for entry in mrs.bibliography}
    violations = []
    for section in mrs.walk():
        for node in iter_inline(section.content):
            if node.get("kind") == "sectionRef" and node["target"] not in known_sections:
                violations.append(Violation(f"Section {section.number or section.id}", f"section reference to unknown id {node['target']!r}"))
            if node.get("kind") == "biblioRef" and node["key"] and node["key"].lower() not in known_biblio:
                violations.append(Violation(f"Section {section.number or section.id}", f"citation of unknown bibliography key [{node['key']}]"))
    for requirement in mrs.requirements:
        if requirement["section"] not in known_sections:
            violations.append(Violation(f"Requirement {requirement['id']}", f"unknown section {requirement['section']!r}"))
    return violations
