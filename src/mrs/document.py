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
    def after_main(self) -> bool:
        return self.data.get("placement") == "afterMain"

    @property
    def in_toc(self) -> bool:
        return "no-toc" not in self.flags


@dataclass(frozen=True)
class LocalDefinition:
    id: str
    text: str
    section_label: str
    dfn_type: str
    dfn_for: str | None

    @property
    def disambiguation(self) -> str:
        if self.dfn_for is not None:
            return f"{self.dfn_type} for {', '.join(split_for_values(self.dfn_for))}"
        return "definition of" if self.dfn_type == "dfn" else f"({self.dfn_type})"


def split_for_values(value: str) -> list[str]:
    values, depth, current = [], 0, ""
    for character in value:
        depth += {"(": 1, ")": -1}.get(character, 0)
        if character == "," and depth == 0:
            values.append(current.strip())
            current = ""
        else:
            current += character
    if current.strip():
        values.append(current.strip())
    return values


class MrsDocument:
    def __init__(self, data: dict):
        self.data = data
        self.sections = [self._wrap(section, 1, None) for section in data["sections"]]
        self._by_id = {section.id: section for section in self.walk()}
        self._biblio = {entry["key"].lower(): entry for entry in data.get("bibliography", [])}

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
        return self._biblio.get(key.lower())

    def authored_sections(self) -> list[Section]:
        return [section for section in self.sections if not section.generated and not section.after_main]

    def back_matter(self) -> list[Section]:
        return [section for section in self.sections if section.generated or section.after_main]

    def toc_sections(self) -> list[Section]:
        return [section for section in self.sections if section.in_toc]

    def local_definitions(self) -> list[LocalDefinition]:
        definitions = []
        previous: Section | None = None
        for section in self.walk():
            heading_attrs = section.data.get("attrs", {})
            if "data-dfn-type" in heading_attrs:
                label = (previous.number if previous else None) or "Unnumbered section"
                definitions.extend(self._definitions(section.id, heading_attrs, section.title, label))
            label = section.number or "Unnumbered section"
            for node in iter_inline(section.content):
                if node.get("kind") == "dfn":
                    attrs = {**node.get("attrs", {}), "data-dfn-type": node["dfnType"]}
                    definitions.extend(self._definitions(node["id"], attrs, node["content"], label))
            previous = section
        return definitions

    @staticmethod
    def _definitions(definition_id: str, attrs: dict, content: list, label: str) -> list[LocalDefinition]:
        if attrs["data-dfn-type"] == "argument":
            return []
        if attrs.get("data-lt") == "":
            return []
        texts = [text.strip() for text in attrs["data-lt"].split("|")] if "data-lt" in attrs else [plain_text(content).strip()]
        texts += [text.strip() for text in attrs.get("data-local-lt", "").split("|") if text.strip()]
        texts = [" ".join(text.split()) for text in texts if text]
        return [LocalDefinition(definition_id, text, label, attrs["data-dfn-type"], attrs.get("data-dfn-for")) for text in texts]


def iter_inline(blocks: list[dict]) -> Iterator[dict]:
    for block in blocks:
        yield from _iter_nodes(block)


def _iter_nodes(node) -> Iterator[dict]:
    if isinstance(node, dict):
        yield node
        for key in ("content", "items", "groups", "rows", "cells"):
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


def iter_blocks(blocks: list[dict]) -> Iterator[dict]:
    for block in blocks:
        yield block
        for item in block.get("items", []):
            yield from iter_blocks(item["content"])
        for group in block.get("groups", []):
            for row in group["rows"]:
                for cell in row["cells"]:
                    yield from iter_blocks(cell["content"])
        if block["kind"] in ("container", "element"):
            yield from iter_blocks(block["content"])
