import json
import re

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

from mrs.inline import merge_text, trim_edges

HEADING_TAGS = ("h2", "h3", "h4", "h5", "h6")
SECTION_FLAGS = ("no-num", "no-ref", "no-toc")
GENERATED_BACK_MATTER = ("index", "references")
SECTION_REF = re.compile(r"^§\s")
REFS_DATA = re.compile(r"let refsData = (\{.*?\n\});", re.DOTALL)
DFN_PANEL_DATA = re.compile(r"let dfnPanelData = (\{.*?\n\});", re.DOTALL)
TRAILING_COMMA = re.compile(r",\s*\}$")
INLINE_TAGS = frozenset(
    {"var", "code", "em", "strong", "cite", "small", "u", "span", "b", "i", "sub", "sup", "kbd", "samp", "abbr", "time", "mark", "q", "bdi"}
)
LINK_ATTRIBUTES = ("rel", "hreflang", "lang", "title")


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
        }

    def _spec(self) -> dict:
        head = self.document.select_one("div.head")
        subtitle = head.select_one("#subtitle")
        time = subtitle.find("time")
        abstract = self.document.select_one('[data-fill-with="abstract"]')
        return {
            "title": self.document.select_one("h1#title").get_text(),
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
        if heading.get("data-algorithm") is not None:
            section["algorithm"] = collapse_text(heading["data-algorithm"])
        flags = [flag for flag in SECTION_FLAGS if flag in classes]
        if flags:
            section["flags"] = flags
        section["content"] = []
        section["sections"] = []
        return section

    def _back_matter_titles(self) -> list[dict]:
        return [self._generated_section(section_id, section_id) for section_id in GENERATED_BACK_MATTER]

    def _generated_section(self, section_id: str, generator: str) -> dict:
        heading = self.document.find(id=section_id)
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
        if node.name == "p":
            return self._paragraph(node)
        if node.name in ("ul", "ol"):
            return self._list(node)
        if node.name == "dl":
            return self._definition_list(node)
        if node.name == "div" and not node.get("data-fill-with"):
            return self._container(node)
        self.unmodeled.append(node.name)
        return {"kind": "html", "html": str(node)}

    def _paragraph(self, node: Tag) -> dict:
        block = {"kind": "paragraph"}
        classes = node.get("class", [])
        if classes:
            block["variant"] = " ".join(classes)
        if node.get("id"):
            block["id"] = node["id"]
        block["content"] = self._inline_content(node)
        return block

    def _list(self, node: Tag) -> dict:
        block = {"kind": "list", "ordered": node.name == "ol"}
        if node.get("class"):
            block["class"] = " ".join(node["class"])
        block["items"] = [{"content": self._mixed_content(item)} for item in node.find_all("li", recursive=False)]
        return block

    def _definition_list(self, node: Tag) -> dict:
        return {
            "kind": "definitionList",
            "items": [
                {"role": "term" if child.name == "dt" else "description", "content": self._mixed_content(child)}
                for child in node.find_all(["dt", "dd"], recursive=False)
            ],
        }

    def _container(self, node: Tag) -> dict:
        block = {"kind": "container"}
        if node.get("class"):
            block["class"] = " ".join(node["class"])
        if node.get("id"):
            block["id"] = node["id"]
        block["content"] = self._mixed_content(node)
        return block

    def _mixed_content(self, node: Tag) -> list[dict]:
        blocks: list[dict] = []
        pending: list = []
        for child in node.children:
            if isinstance(child, Tag) and child.name in ("p", "ul", "ol", "dl", "div", "pre", "table", "blockquote"):
                if pending:
                    run = trim_edges(merge_text(self._inline_nodes(pending)))
                    if run:
                        blocks.append({"kind": "inline", "content": run})
                    pending = []
                block = self._block(child)
                if block is not None:
                    blocks.append(block)
            else:
                pending.append(child)
        if pending:
            run = trim_edges(merge_text(self._inline_nodes(pending)))
            if run:
                blocks.append({"kind": "inline", "content": run})
        return blocks

    def _inline_content(self, node: Tag) -> list:
        return trim_edges(merge_text(self._inline_nodes(node.children)))

    def _inline_nodes(self, nodes) -> list:
        result = []
        for node in nodes:
            converted = self._inline(node)
            if converted is not None:
                result.append(converted)
        return result

    def _inline(self, node):
        if isinstance(node, Comment):
            return None
        if isinstance(node, NavigableString):
            return re.sub(r"\s+", " ", str(node))
        if node.name == "a":
            return self._anchor(node)
        if node.name == "dfn":
            return self._dfn(node)
        if node.name in INLINE_TAGS:
            return self._element(node, node.name)
        if node.name == "img":
            return {"kind": "img", "attrs": flat_attrs(node)}
        if node.name == "br":
            return {"kind": "br"}
        self.unmodeled.append(node.name)
        return {"kind": "html", "html": str(node)}

    def _element(self, node: Tag, kind: str) -> dict:
        element = {"kind": kind}
        attrs = flat_attrs(node)
        if attrs:
            element["attrs"] = attrs
        element["content"] = merge_text(self._inline_nodes(node.children))
        return element

    def _anchor(self, node: Tag):
        classes = node.get("class", [])
        href = node.get("href")
        if "self-link" in classes:
            return None
        if node.get("data-link-type") == "biblio":
            return {"kind": "biblioRef", "key": node.get_text().strip("[]")}
        if node.get("data-link-type"):
            reference = {"kind": "xref", "href": href, "linkType": node["data-link-type"]}
            if classes:
                reference["class"] = " ".join(classes)
            reference["content"] = merge_text(self._inline_nodes(node.children))
            return reference
        if href and href.startswith("#") and SECTION_REF.match(node.get_text()):
            return {"kind": "sectionRef", "target": href[1:]}
        link = {"kind": "link", "href": href}
        for attribute in LINK_ATTRIBUTES:
            if node.get(attribute) is not None:
                link[attribute] = " ".join(node[attribute]) if isinstance(node[attribute], list) else node[attribute]
        if node.get("id"):
            link["id"] = node["id"]
        link["content"] = merge_text(self._inline_nodes(node.children))
        return link

    def _dfn(self, node: Tag) -> dict:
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
        if extra:
            definition["attrs"] = extra
        definition["content"] = merge_text(self._inline_nodes(node.children))
        return definition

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
            return {"content": self._inline_content(description)}
        entry = {"authors": authors[:-1], "title": parts[1].get_text(), "url": parts[1]["href"]}
        notes = middle.removeprefix(".").removesuffix("URL:").strip()
        if notes:
            entry["notes"] = [note.strip() for note in notes.rstrip(".").split(". ")]
        return entry


def flat_attrs(node: Tag) -> dict:
    return {key: (" ".join(value) if isinstance(value, list) else value) for key, value in node.attrs.items()}


def collapse_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def extract(html: str) -> tuple[dict, list[str]]:
    extractor = Extractor(html)
    return extractor.extract(), extractor.unmodeled
