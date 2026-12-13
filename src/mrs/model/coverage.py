from collections import Counter
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

from mrs.model.tokens import normalize_sentence

NON_NORMATIVE = frozenset({"note", "example", "XXX", "issue", "big-issue"})


@dataclass
class Coverage:
    found: int
    covered: int
    missing: list[str] = field(default_factory=list)

    @property
    def ratio(self) -> float:
        return 1.0 if self.found == 0 else self.covered / self.found


@dataclass
class CoverageReport:
    definitions: Coverage
    steps: Coverage
    idl: Coverage
    formal_steps: int
    total_steps: int
    formal_conditions: int
    total_conditions: int

    def rows(self) -> list[tuple[str, str]]:
        return [
            ("Definitions covered", _ratio(self.definitions.covered, self.definitions.found)),
            ("Algorithm steps covered", _ratio(self.steps.covered, self.steps.found)),
            ("Web IDL blocks covered", _ratio(self.idl.covered, self.idl.found)),
            ("Steps formalized", _ratio(self.formal_steps, self.total_steps)),
            ("Step conditions formalized", _ratio(self.formal_conditions, self.total_conditions)),
        ]

    @property
    def complete(self) -> bool:
        return all(part.covered == part.found for part in (self.definitions, self.steps, self.idl))

    def markdown(self, name: str) -> str:
        table = "\n".join(f"| {label} | {value.strip()} |" for label, value in self.rows())
        missing = [*(f"- definition `{item}`" for item in self.definitions.missing), *(f"- step: {item}" for item in self.steps.missing)]
        return f"""# Requirements coverage: {name}

Units are enumerated independently in the original HTML and in the view generated from the requirements model.
A formalized step has no free-text node left in its structure, and its regenerated wording matches the original.

| Measure | Result |
|---|---|
{table}

## Missing from the model

{chr(10).join(missing) or "Nothing."}
"""

    def summary(self) -> str:
        return "\n".join(f"  {label:<28} {value}" for label, value in self.rows())


def _ratio(part: int, whole: int) -> str:
    share = 1.0 if whole == 0 else part / whole
    return f"{share:7.2%}  ({part}/{whole})"


def _normative(element: Tag) -> bool:
    for ancestor in [element, *element.parents]:
        if not isinstance(ancestor, Tag):
            continue
        if NON_NORMATIVE & set(ancestor.get("class", [])) or ancestor.name in ("nav", "figure"):
            return False
    return True


def _own_sentence(item: Tag) -> str:
    lead = item.find("p", recursive=False)
    if lead is not None:
        return normalize_sentence(lead.get_text())
    parts = [child.get_text() if isinstance(child, Tag) else str(child) for child in item.children if not (isinstance(child, Tag) and child.name in ("ol", "ul", "div", "p"))]
    return normalize_sentence("".join(parts))


def original_units(html: str) -> dict:
    main = BeautifulSoup(html, "html5lib").find("main")
    definitions = {
        element["id"]
        for element in main.find_all(attrs={"data-dfn-type": True, "id": True})
        if _normative(element) and element.get("data-dfn-type") != "argument" or element.name.startswith("h")
    }
    steps = Counter(
        _own_sentence(item)
        for ordered in main.find_all("ol")
        if _normative(ordered)
        for item in ordered.find_all("li", recursive=False)
    )
    idl = sum(1 for block in main.find_all("pre") if "idl" in block.get("class", []) and _normative(block))
    return {"definitions": definitions, "steps": steps, "idl": idl}


def view_units(html: str) -> dict:
    document = BeautifulSoup(html, "html5lib")
    return {
        "definitions": {row["data-id"] for row in document.select('[data-unit="definition"]')},
        "steps": Counter(normalize_sentence(item.select_one(":scope > .text").get_text()) for item in document.select('[data-unit="step"]')),
        "idl": len(document.select('[data-unit="idl"]')),
    }


def measure(original_html: str, view_html: str, model: dict) -> CoverageReport:
    from mrs.model.derive import iter_steps
    from mrs.model.grammar import is_formal

    original = original_units(original_html)
    view = view_units(view_html)
    steps = [step for algorithm in model["algorithms"] for step in iter_steps(algorithm["steps"])]
    conditions = [step["condition"] for step in steps if "condition" in step] + [
        condition for step in steps for condition in step.get("conditions", [])
    ]
    missing_steps = sorted((original["steps"] - view["steps"]).elements())
    return CoverageReport(
        definitions=Coverage(
            len(original["definitions"]),
            len(original["definitions"] & view["definitions"]),
            sorted(original["definitions"] - view["definitions"]),
        ),
        steps=Coverage(sum(original["steps"].values()), sum((original["steps"] & view["steps"]).values()), missing_steps),
        idl=Coverage(original["idl"], min(original["idl"], view["idl"])),
        formal_steps=sum(1 for step in steps if step["formal"]),
        total_steps=len(steps),
        formal_conditions=sum(1 for condition in conditions if is_formal(condition)),
        total_conditions=len(conditions),
    )
