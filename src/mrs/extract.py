import json
import re

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

from mrs.inline import merge_text, trim_edges

HEADING_TAGS = ("h2", "h3", "h4", "h5", "h6")
SECTION_FLAGS = ("no-num", "no-ref", "no-toc")
GENERATED_HEADING_CLASSES = ("heading", "settled", "algorithm")
GENERATED_BACK_MATTER = ("index", "references", "idl-index")
SECTION_REF = re.compile(r"^§\s")
REFS_DATA = re.compile(r"let refsData = (\{.*?\n\});", re.DOTALL)
DFN_PANEL_DATA = re.compile(r"let dfnPanelData = (\{.*?\n\});", re.DOTALL)
TRAILING_COMMA = re.compile(r",\s*\}$")
INLINE_TAGS = frozenset(
    {"var", "code", "em", "strong", "cite", "small", "u", "span", "b", "i", "sub", "sup", "kbd", "samp", "abbr", "time", "mark", "q", "bdi"}
)
BLOCK_TAGS = frozenset({"p", "ul", "ol", "dl", "div", "pre", "table", "blockquote", "hr", "figure", "details", "section", "aside"})


class Extractor:
    def __init__(self, html: str):
        self.document = BeautifulSoup(html, "html5lib")
        self.unmodeled: list[str] = []

    def extract(self) -> dict:
        main = self.document.find("main")
        return {
            "mrsVersion": "0.1.0",
            "spec": self._spec(),
            "presentation": self._presentation(),
            "sections": self._sections(list(main.children)) + self._back_matter_titles(),
            "crossReferences": self._cross_references(),
            "bibliography": self._bibliography(),
            "annotations": self._annotations(),
        }

    def _spec(self) -> dict:
        head = self.document.select_one("div.head")
        subtitle = head.select_one("#subtitle")
        time = subtitle.find("time")
        abstract = self.document.select_one('[data-fill-with="abstract"]')
        return {
            "title": self.document.select_one("h1#title").get_text(),
            "titleClass": " ".join(self.document.select_one("h1#title").get("class", [])),
            "documentTitle": self.document.title.get_text(),
            "status": collapse_text(subtitle.contents[0]).removesuffix(" — Last Updated"),
            "updated": {"date": time["datetime"], "display": time.get_text()},
            "metadata": self._metadata(head.select_one('[data-fill-with="spec-metadata"] dl')),
            "abstract": self._blocks([child for child in abstract.children if child.name != "h2"]),
        }

    def _metadata(self, definition_list: Tag) -> list[dict]:
        entries = []
        for child in definition_list.find_all(["dt", "dd"], recursive=False):
            if child.name == "dt":
                entries.append({"label": self._inline_content(child), "values": []})
            else:
                entry = {"content": self._inline_content(child)}
                if child.get("id"):
                    entry["id"] = child["id"]
                entries[-1]["values"].append(entry)
        return entries

    def _presentation(self) -> dict:
        head = self.document.head
        logo = self.document.select_one("div.head a.logo")
        image = logo.find("img")
        return {
            "lang": self.document.html.get("lang", "en"),
            "bodyClass": " ".join(self.document.body.get("class", [])),
            "meta": [
                {key: value for key, value in meta.attrs.items()}
                for meta in head.find_all("meta")
            ],
            "links": [
                {key: (" ".join(value) if isinstance(value, list) else value) for key, value in link.attrs.items()}
                for link in head.find_all("link")
            ],
            "scripts": [script.attrs for script in head.find_all("script") if script.get("src")],
            "logo": {
                "href": logo["href"],
                "image": {key: (" ".join(value) if isinstance(value, list) else value) for key, value in image.attrs.items()},
            },
        }

    def _sections(self, nodes: list) -> list[dict]:
        root: dict = {"sections": [], "content": []}
        stack = [(1, root)]
        for node in nodes:
            if isinstance(node, Tag) and node.name in HEADING_TAGS:
                level = int(node.name[1])
                section = self._section_from_heading(node)
                while stack[-1][0] >= level:
                    stack.pop()
                stack[-1][1]["sections"].append(section)
                stack.append((level, section))
            else:
                block = self._block(node)
                if block is not None:
                    stack[-1][1]["content"].append(block)
        return root["sections"]

    def _section_from_heading(self, heading: Tag) -> dict:
        classes = heading.get("class", [])
        section = {
            "id": heading["id"],
            "title": self._inline_content(heading.select_one("span.content")),
        }
        if heading.get("data-level"):
            section["number"] = heading["data-level"]
        old_ids = [span["id"] for span in heading.select("span.bs-old-id[id]")]
        if old_ids:
            section["oldIds"] = old_ids
        if heading.get("data-algorithm") is not None:
            section["algorithm"] = collapse_text(heading["data-algorithm"])
        flags = [flag for flag in SECTION_FLAGS if flag in classes]
        if flags:
            section["flags"] = flags
        extra_classes = [name for name in classes if name not in (*SECTION_FLAGS, *GENERATED_HEADING_CLASSES)]
        if extra_classes:
            section["class"] = " ".join(extra_classes)
        leftovers = {
            key: value
            for key, value in flat_attrs(heading).items()
            if key not in ("class", "id", "data-level", "data-algorithm")
        }
        if leftovers:
            section["attrs"] = leftovers
        section["content"] = []
        section["sections"] = []
        return section

    def _back_matter_titles(self) -> list[dict]:
        main = self.document.find("main")
        chunks: list[list] = []
        for node in main.next_siblings:
            if isinstance(node, Tag) and (node.name in ("script", "details") or node.get("data-fill-with") == "abstract"):
                continue
            if isinstance(node, Tag) and node.name == "h2":
                chunks.append([node])
            elif chunks:
                chunks[-1].append(node)
        sections = []
        for chunk in chunks:
            heading = chunk[0]
            generator = self._generator_for(heading)
            if generator:
                sections.append(self._generated_section(heading["id"], generator))
            else:
                for section in self._sections(chunk):
                    section["placement"] = "afterMain"
                    sections.append(section)
        return sections

    def _generator_for(self, heading: Tag) -> str | None:
        following = {sibling.get("id") for sibling in heading.find_next_siblings("h3", limit=2)}
        if "index-defined-here" in following or "index-defined-elsewhere" in following:
            return "index"
        if heading["id"] in GENERATED_BACK_MATTER:
            return heading["id"]
        return None

    def _generated_section(self, section_id: str, generator: str) -> dict:
        heading = self.document.find(HEADING_TAGS, id=section_id)
        children = []
        sibling = heading.find_next_sibling()
        while sibling is not None and sibling.name != heading.name:
            if sibling.name == f"h{int(heading.name[1]) + 1}" and sibling.get("id"):
                children.append(self._generated_section(sibling["id"], generator))
            sibling = sibling.find_next_sibling()
        return {
            "id": section_id,
            "title": [heading.select_one("span.content").get_text()],
            "generated": generator,
            "flags": ["no-num", "no-ref"],
            "content": [],
            "sections": children,
        }

    def _blocks(self, nodes) -> list[dict]:
        return [block for block in (self._block(node) for node in nodes) if block is not None]

    def _block(self, node) -> dict | None:
        if isinstance(node, Comment):
            return None
        if isinstance(node, NavigableString):
            text = collapse_text(node)
            return {"kind": "inline", "content": [text]} if text else None
        handler = {
            "p": self._paragraph,
            "ul": self._list,
            "ol": self._list,
            "dl": self._definition_list,
            "div": self._container,
            "pre": self._preformatted,
            "table": self._table,
            "hr": lambda node: self._common(node, {"kind": "rule"}),
        }.get(node.name)
        if handler is not None:
            return handler(node)
        self.unmodeled.append(node.name)
        return self._generic_element(node)

    def _generic_element(self, node: Tag) -> dict:
        block = {"kind": "element", "tag": node.name}
        attrs = flat_attrs(node)
        if attrs:
            block["attrs"] = attrs
        block["content"] = self._mixed_content(node)
        return block

    def _common(self, node: Tag, block: dict, modeled: tuple[str, ...] = ()) -> dict:
        classes = " ".join(node.get("class", []))
        if classes:
            block["class"] = classes
        if node.get("id"):
            block["id"] = node["id"]
        leftovers = {
            key: value
            for key, value in flat_attrs(node).items()
            if key not in ("class", "id", *modeled) and not (key == "role" and value == "note" and "note" in classes.split())
        }
        if leftovers:
            block["attrs"] = leftovers
        return block

    def _paragraph(self, node: Tag) -> dict:
        block = self._common(node, {"kind": "paragraph"})
        block["content"] = self._inline_content(node)
        return block

    def _list(self, node: Tag) -> dict:
        block = self._common(node, {"kind": "list", "ordered": node.name == "ol"})
        block["items"] = [
            self._common(item, {}) | {"content": self._mixed_content(item)} for item in node.find_all("li", recursive=False)
        ]
        return block

    def _definition_list(self, node: Tag) -> dict:
        block = self._common(node, {"kind": "definitionList"})
        block["items"] = [
            self._common(child, {"role": "term" if child.name == "dt" else "description"}) | {"content": self._mixed_content(child)}
            for child in node.find_all(["dt", "dd"], recursive=False)
        ]
        return block

    def _container(self, node: Tag) -> dict:
        block = self._common(node, {"kind": "container"})
        block["content"] = self._mixed_content(node)
        return block

    def _preformatted(self, node: Tag) -> dict:
        block = self._common(node, {"kind": "preformatted"})
        block["content"] = merge_text(self._inline_nodes(node.children, preserve=True))
        return block

    def _table(self, node: Tag) -> dict:
        block = self._common(node, {"kind": "table"})
        groups = []
        for group in node.find_all(["thead", "tbody", "tfoot"], recursive=False):
            rows = []
            for row in group.find_all("tr", recursive=False):
                cells = [
                    self._common(cell, {"header": cell.name == "th"}) | {"content": self._mixed_content(cell)}
                    for cell in row.find_all(["th", "td"], recursive=False)
                ]
                rows.append(self._common(row, {}) | {"cells": cells})
            groups.append(self._common(group, {"group": group.name}) | {"rows": rows})
        block["groups"] = groups
        return block

    def _mixed_content(self, node: Tag) -> list[dict]:
        blocks: list[dict] = []
        pending: list = []

        def flush():
            run = trim_edges(merge_text(self._inline_nodes(pending)))
            if run:
                blocks.append({"kind": "inline", "content": run})
            pending.clear()

        for child in node.children:
            if isinstance(child, Tag) and child.name in BLOCK_TAGS:
                flush()
                block = self._block(child)
                if block is not None:
                    blocks.append(block)
            else:
                pending.append(child)
        flush()
        return blocks

    def _inline_content(self, node: Tag) -> list:
        return trim_edges(merge_text(self._inline_nodes(node.children)))

    def _inline_nodes(self, nodes, preserve: bool = False) -> list:
        result = []
        for node in nodes:
            converted = self._inline(node, preserve)
            if converted is not None:
                result.append(converted)
        return result

    def _inline(self, node, preserve: bool = False):
        if isinstance(node, Comment):
            return None
        if isinstance(node, NavigableString):
            return str(node) if preserve else re.sub(r"\s+", " ", str(node))
        if node.name == "a":
            return self._anchor(node, preserve)
        if node.name == "dfn" and node.get("id") and node.get("data-dfn-type"):
            return self._dfn(node, preserve)
        if node.name == "img":
            return {"kind": "img", "attrs": flat_attrs(node)}
        if node.name == "br":
            return {"kind": "br"}
        if node.name not in INLINE_TAGS and node.name != "dfn":
            self.unmodeled.append(node.name)
            return self._element(node, "element", preserve) | {"tag": node.name}
        if node.name == "dfn":
            return self._element(node, "element", preserve) | {"tag": "dfn"}
        return self._element(node, node.name, preserve)

    def _element(self, node: Tag, kind: str, preserve: bool = False) -> dict:
        element = {"kind": kind}
        attrs = flat_attrs(node)
        if attrs:
            element["attrs"] = attrs
        element["content"] = merge_text(self._inline_nodes(node.children, preserve))
        return element

    def _anchor(self, node: Tag, preserve: bool = False):
        classes = node.get("class", [])
        href = node.get("href")
        if "self-link" in classes:
            return None
        if node.get("data-link-type") == "biblio":
            return {"kind": "biblioRef", "key": node.get_text().strip("[]")}
        content = merge_text(self._inline_nodes(node.children, preserve))
        if node.get("data-link-type"):
            reference = {"kind": "xref", "href": href, "linkType": node["data-link-type"]}
            if classes:
                reference["class"] = " ".join(classes)
            if node.get("id") and not node["id"].startswith("ref-for-"):
                reference["id"] = node["id"]
            leftovers = {key: value for key, value in flat_attrs(node).items() if key not in ("class", "href", "data-link-type", "id")}
            if leftovers:
                reference["attrs"] = leftovers
            reference["content"] = content
            return reference
        if href and href.startswith("#") and SECTION_REF.match(node.get_text()) and node.get_text().strip() != "§":
            return {"kind": "sectionRef", "target": href[1:]}
        link = {"kind": "link", "href": href}
        leftovers = {key: value for key, value in flat_attrs(node).items() if key != "href"}
        if leftovers:
            link["attrs"] = leftovers
        link["content"] = content
        return link

    def _dfn(self, node: Tag, preserve: bool = False) -> dict:
        definition = {"kind": "dfn", "id": node["id"], "dfnType": node.get("data-dfn-type", "dfn")}
        if node.get("data-export") is not None:
            definition["export"] = True
        elif node.get("data-noexport") is not None:
            definition["export"] = False
        extra = {
            key: value
            for key, value in flat_attrs(node).items()
            if key not in ("id", "class", "data-dfn-type", "data-export", "data-noexport")
        }
        extra_classes = [name for name in node.get("class", []) if name != "dfn-paneled"]
        if extra_classes:
            extra["class"] = " ".join(extra_classes)
        if extra:
            definition["attrs"] = extra
        definition["content"] = merge_text(self._inline_nodes(node.children, preserve))
        return definition

    def _annotations(self) -> list[dict]:
        annotations = []
        for details in self.document.body.find_all("details", recursive=False):
            summary = details.find("summary")
            annotations.append(
                {
                    "attrs": flat_attrs(details),
                    "summary": merge_text(self._inline_nodes(summary.children)),
                }
            )
        return annotations

    def _cross_references(self) -> list[dict]:
        refs_data = self._script_json(REFS_DATA)
        panels = self._script_json(DFN_PANEL_DATA)
        index_groups = self._index_groups()
        references = []
        for panel_id, panel in panels.items():
            if not panel.get("external"):
                continue
            url = panel["url"]
            data = refs_data.get(url, {})
            references.append(
                {
                    "href": url,
                    "term": panel["dfnText"],
                    "linkText": link_text(panel["dfnText"], data),
                    "type": data.get("type", "dfn"),
                    "spec": data.get("spec", ""),
                    "biblioKey": index_groups.get(panel_id, ""),
                }
            )
        return sorted(references, key=lambda reference: reference["href"])

    def _index_groups(self) -> dict[str, str]:
        groups = {}
        elsewhere = self.document.find(id="index-defined-elsewhere")
        index_list = elsewhere.find_next_sibling("ul")
        for item in index_list.find_all("li", recursive=False):
            key = item.find("a", attrs={"data-link-type": "biblio"}).get_text().strip("[]")
            for term in item.select("ul > li > span[id]"):
                groups[term["id"]] = key
        return groups

    def _script_json(self, pattern: re.Pattern) -> dict:
        for script in self.document.find_all("script"):
            match = pattern.search(script.string or "")
            if match:
                return json.loads(TRAILING_COMMA.sub("}", match.group(1)))
        return {}

    def _bibliography(self) -> list[dict]:
        entries = []
        for status, section_id in (("normative", "normative"), ("informative", "informative")):
            heading = self.document.find(id=section_id)
            if heading is None:
                continue
            definition_list = heading.find_next_sibling("dl")
            for term in definition_list.find_all("dt", recursive=False):
                entries.append({"key": term.get_text().strip().strip("[]"), "status": status, **self._biblio_entry(term.find_next_sibling("dd"))})
        return entries

    def _biblio_entry(self, description: Tag) -> dict:
        parts = [part for part in description.contents if not (isinstance(part, NavigableString) and not part.strip())]
        structured = (
            len(parts) == 4
            and isinstance(parts[0], NavigableString)
            and isinstance(parts[2], NavigableString)
            and getattr(parts[1], "name", None) == "a"
            and getattr(parts[3], "name", None) == "a"
            and parts[1].find("cite") is not None
            and parts[1].get("href") == parts[3].get("href") == parts[3].get_text()
        )
        middle = collapse_text(parts[2]) if structured else ""
        authors = collapse_text(parts[0]) if structured else ""
        if not structured or not authors.endswith(".") or not middle.startswith(".") or not middle.endswith("URL:"):
            cite = description.find("cite")
            fallback = {"title": cite.get_text()} if cite else {}
            return fallback | {"content": self._inline_content(description)}
        entry = {"authors": authors[:-1], "title": parts[1].get_text(), "url": parts[1]["href"]}
        notes = middle.removeprefix(".").removesuffix("URL:").strip()
        if notes:
            entry["notes"] = [note.strip() for note in notes.rstrip(".").split(". ")]
        return entry


FOR_QUALIFIER = re.compile(r" \(for .*\)$")


def link_text(display: str, refs_entry: dict) -> str:
    base = FOR_QUALIFIER.sub("", display)
    if refs_entry.get("displayText") == base:
        return refs_entry["text"]
    return base.lower() if refs_entry.get("type", "dfn") == "dfn" else base


def flat_attrs(node: Tag) -> dict:
    return {key: (" ".join(value) if isinstance(value, list) else value) for key, value in node.attrs.items()}


def collapse_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def extract(html: str) -> tuple[dict, list[str]]:
    extractor = Extractor(html)
    return extractor.extract(), extractor.unmodeled
