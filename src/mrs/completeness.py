from collections import defaultdict
from dataclasses import dataclass, field

from mrs.source import SourceSpec, Unit

UNIT_LABELS = {
    "statement": "Normative statements (RFC 2119)",
    "step": "Algorithm steps",
    "idl": "Web IDL definitions",
}


@dataclass
class Capture:
    kind: str
    found: int = 0
    missing: list[Unit] = field(default_factory=list)

    @property
    def captured(self) -> int:
        return self.found - len(self.missing)

    @property
    def ratio(self) -> float:
        return 1.0 if self.found == 0 else self.captured / self.found


@dataclass
class CompletenessReport:
    captures: dict[str, Capture]
    requirements: int
    concepts: int

    @property
    def complete(self) -> bool:
        return all(not capture.missing for capture in self.captures.values())

    def rows(self) -> list[tuple[str, str]]:
        return [(UNIT_LABELS[kind], f"{capture.ratio:7.2%}  ({capture.captured}/{capture.found})") for kind, capture in self.captures.items()]

    def summary(self) -> str:
        lines = [f"  {label:<34} {value}" for label, value in self.rows()]
        return "\n".join([*lines, f"  {'Requirement records':<34} {self.requirements}", f"  {'Concepts':<34} {self.concepts}"])

    def markdown(self, name: str) -> str:
        table = "\n".join(f"| {label} | {value.strip()} |" for label, value in self.rows())
        missing = [
            f"- {UNIT_LABELS[kind].lower()} in `#{unit.section}`: {unit.text[:200]}"
            for kind, capture in self.captures.items()
            for unit in capture.missing
        ]
        return f"""# Completeness: {name}

Normative units are found in the original spec independently of the MRS. A unit is captured when a
requirement record in the same section quotes it (statements and steps) or a concept lists it (Web IDL).

| Unit | Captured |
|---|---|
{table}
| Requirement records | {self.requirements} |
| Concepts | {self.concepts} |

## Not captured

{chr(10).join(missing) or "Nothing."}
"""


def measure(document: dict, source: SourceSpec) -> CompletenessReport:
    quotes = defaultdict(list)
    for requirement in document["requirements"]:
        quotes[requirement["section"]].extend(citation["quote"] for citation in requirement["sources"])
    anchors = {concept["anchor"] for concept in document["concepts"]} | {
        member["anchor"] for concept in document["concepts"] for member in concept.get("members", [])
    }
    captures = {kind: Capture(kind) for kind in UNIT_LABELS}
    repeats = defaultdict(list)
    for unit in source.units:
        captures[unit.kind].found += 1
        if unit.kind == "idl":
            if unit.anchor not in anchors:
                captures["idl"].missing.append(unit)
        else:
            repeats[(unit.kind, unit.section, unit.text)].append(unit)
    for (kind, section, _), units in repeats.items():
        citations = sum(1 for quote in quotes[section] if units[0].matches(quote))
        captures[kind].missing.extend(units[citations:])
    return CompletenessReport(captures, len(document["requirements"]), len(document["concepts"]))


def requirements_for(document: dict, unit: Unit) -> list[dict]:
    return [
        requirement
        for requirement in document["requirements"]
        if requirement["section"] == unit.section and any(unit.matches(citation["quote"]) for citation in requirement["sources"])
    ]
