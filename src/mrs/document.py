from collections.abc import Iterator
from dataclasses import dataclass, field


@dataclass
class Section:
    data: dict
    depth: int
    parent: "Section | None" = None
    children: list["Section"] = field(default_factory=list)

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def title(self) -> list:
        return self.data["title"]

    @property
    def number(self) -> str | None:
        return self.data.get("number")

    @property
    def algorithm(self) -> str | None:
        return self.data.get("algorithm")

    @property
    def flags(self) -> list[str]:
        return self.data.get("flags", [])

    @property
    def generated(self) -> str | None:
        return self.data.get("generated")

    @property
    def content(self) -> list[dict]:
        return self.data["content"]

    @property
    def in_toc(self) -> bool:
        return "no-toc" not in self.flags


@dataclass(frozen=True)
class LocalDefinition:
    id: str
    content: list
    section_label: str


class MrsDocument:
    def __init__(self, data: dict):
        self.data = data
        self.sections = [self._wrap(section, 1, None) for section in data["sections"]]
        self._by_id = {section.id: section for section in self.walk()}
        self._biblio = {entry["key"]: entry for entry in data.get("bibliography", [])}

    def _wrap(self, data: dict, depth: int, parent: Section | None) -> Section:
        section = Section(data, depth, parent)
        section.children = [self._wrap(child, depth + 1, section) for child in data.get("sections", [])]
        return section

    @property
    def spec(self) -> dict:
        return self.data["spec"]

    @property
    def presentation(self) -> dict:
        return self.data["presentation"]

    @property
    def cross_references(self) -> list[dict]:
        return self.data.get("crossReferences", [])

    @property
    def bibliography(self) -> list[dict]:
        return self.data.get("bibliography", [])

    @property
    def requirements(self) -> list[dict]:
        return self.data.get("requirements", [])

    def walk(self, sections: list[Section] | None = None) -> Iterator[Section]:
        for section in self.sections if sections is None else sections:
            yield section
            yield from self.walk(section.children)

    def section(self, section_id: str) -> Section:
        return self._by_id[section_id]

    def biblio_entry(self, key: str) -> dict | None:
        return self._biblio.get(key)

    def authored_sections(self) -> list[Section]:
        return [section for section in self.sections if not section.generated]

    def generated_sections(self) -> list[Section]:
        return [section for section in self.sections if section.generated]

    def toc_sections(self) -> list[Section]:
        return [section for section in self.sections if section.in_toc]

    def local_definitions(self) -> list[LocalDefinition]:
        definitions = []
        for section in self.walk():
            label = section.number or "Unnumbered section"
            for node in iter_inline(section.content):
                if node.get("kind") == "dfn":
                    definitions.append(LocalDefinition(node["id"], node["content"], label))
        return sorted(definitions, key=lambda definition: plain_text(definition.content).lower())


def iter_inline(blocks: list[dict]) -> Iterator[dict]:
    for block in blocks:
        yield from _iter_nodes(block)


def _iter_nodes(node) -> Iterator[dict]:
    if isinstance(node, dict):
        yield node
        for key in ("content", "items"):
            for child in node.get(key, []) if isinstance(node.get(key), list) else []:
                yield from _iter_nodes(child)


def plain_text(nodes: list) -> str:
    parts = []
    for node in nodes:
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, dict):
            parts.append(plain_text(node.get("content", [])))
    return "".join(parts)
