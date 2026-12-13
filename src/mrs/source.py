import re
from dataclasses import dataclass, field
from bs4 import BeautifulSoup, Comment, NavigableString, Tag

HEADINGS = ("h2", "h3", "h4", "h5", "h6")
NON_NORMATIVE_CLASSES = frozenset({"note", "example", "XXX", "issue", "big-issue", "informative"})
RFC_2119 = re.compile(r"\b(MUST NOT|MUST|REQUIRED|SHALL NOT|SHALL|SHOULD NOT|SHOULD|RECOMMENDED|MAY|OPTIONAL)\b", re.IGNORECASE)
IDL_TYPES = frozenset({"interface", "constructor", "method", "attribute", "dict-member", "dictionary", "enum", "typedef", "callback"})
QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', " ": " "})


def normalize(text: str) -> str:
    return " ".join(text.translate(QUOTES).split()).rstrip(".:;").strip()


@dataclass
class Section:
    id: str
    number: str
    title: str
    level: int
    text: str = ""


@dataclass(frozen=True)
class Unit:
    kind: str
    section: str
    text: str
    anchor: str | None = None

    def matches(self, quote: str) -> bool:
        quote = normalize(quote)
        if not quote:
            return False
        return self.text in quote or (quote in self.text and len(quote) >= 0.6 * len(self.text))


@dataclass
class SourceSpec:
    html: str
    sections: dict[str, Section] = field(default_factory=dict)
    ids: set[str] = field(default_factory=set)
    units: list[Unit] = field(default_factory=list)
    anchor_sections: dict[str, str] = field(default_factory=dict)

    @classmethod
    def parse(cls, html: str) -> "SourceSpec":
        spec = cls(html)
        spec._read(BeautifulSoup(html, "html5lib"))
        return spec

    def units_of(self, kind: str) -> list[Unit]:
        return [unit for unit in self.units if unit.kind == kind]

    def _read(self, document: BeautifulSoup) -> None:
        main = document.find("main") or document.body
        self.ids = {element["id"] for element in document.find_all(id=True)}
        current: Section | None = None
        texts: dict[str, list[str]] = {}
        for element in main.descendants:
            if isinstance(element, Tag) and element.name in HEADINGS and element.get("id"):
                current = self._section(element)
                texts[current.id] = []
                continue
            if current is None:
                continue
            if isinstance(element, Tag) and element.get("id"):
                self.anchor_sections[element["id"]] = current.id
            if isinstance(element, NavigableString) and not isinstance(element, Comment) and element.parent.name not in ("script", "style"):
                texts[current.id].append(str(element))
            if not isinstance(element, Tag) or not current.number or not _normative(element):
                continue
            if element.name == "li" and element.parent.name == "ol":
                self.units.append(Unit("step", current.id, _own_text(element), _algorithm_anchor(element)))
            if element.name in ("p", "li", "dd") and RFC_2119.search(_own_text(element)) and _mentions_keyword(element):
                self.units.append(Unit("statement", current.id, _own_text(element), element.get("id")))
            if element.name == "dfn" and element.get("data-dfn-type") in IDL_TYPES and element.get("id"):
                self.units.append(Unit("idl", current.id, normalize(element.get_text()), element["id"]))
        for section_id, parts in texts.items():
            self.sections[section_id].text = normalize("".join(parts))

    def _section(self, heading: Tag) -> Section:
        number = heading.get("data-level", "")
        title = heading.find(class_="content")
        section = Section(heading["id"], number, normalize((title or heading).get_text()), int(heading.name[1]))
        self.sections[section.id] = section
        return section


def _normative(element: Tag) -> bool:
    return not any(NON_NORMATIVE_CLASSES & set(node.get("class", [])) for node in [element, *element.parents] if isinstance(node, Tag))


def _own_text(element: Tag) -> str:
    lead = element.find("p", recursive=False) if element.name == "li" else None
    if lead is not None:
        return normalize(lead.get_text())
    parts = [child.get_text() if isinstance(child, Tag) else str(child) for child in element.children if not (isinstance(child, Tag) and child.name in ("ol", "ul", "dl", "div", "p", "pre", "table"))]
    return normalize("".join(parts))


def _mentions_keyword(element: Tag) -> bool:
    if element.name == "li" and element.parent.name == "ol":
        return False
    return any(RFC_2119.search(node.get_text()) and node.name in ("em", "strong", "span") and "rfc2119" in node.get("class", []) for node in element.find_all(True, recursive=True)) or bool(
        re.search(r"\b(must|should|may)\b", _own_text(element))
    )


def _algorithm_anchor(element: Tag) -> str | None:
    container = element.find_parent(attrs={"data-algorithm": True})
    if container is not None:
        dfn = container.find("dfn", id=True)
        return dfn["id"] if dfn else None
    for previous in element.find_parent("ol").find_all_previous(["dfn", "dt"], limit=6):
        if previous.name == "dfn" and previous.get("id"):
            return previous["id"]
    return None
