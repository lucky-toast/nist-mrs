import re
from html import escape
from itertools import groupby

from mrs.document import MrsDocument, Section, iter_blocks, plain_text

SECTION_CLASS_ORDER = ("no-num", "no-ref", "no-toc")
GENERATOR = "nist-mrs (machine-readable specification renderer)"


def attr(value: str) -> str:
    return escape(value, quote=True)


def attributes(pairs: dict) -> str:
    rendered = []
    for name, value in pairs.items():
        if value is None:
            continue
        rendered.append(f" {name}" if value == "" else f' {name}="{attr(value)}"')
    return "".join(rendered)


class Renderer:
    def __init__(self, document: MrsDocument):
        self.document = document
        self.headings_linked = False
        self.figure_depth = 0

    def render(self) -> str:
        presentation = self.document.presentation
        return "\n".join(
            [
                f'<!doctype html><html lang="{attr(presentation["lang"])}">',
                self._head(),
                f' <body class="{attr(presentation["bodyClass"])}">',
                self._header(),
                self._abstract(),
                self._toc(),
                "  <main>",
                *(self._section(section) for section in self.document.authored_sections()),
                "  </main>",
                *(self._back_matter_section(section) for section in self.document.back_matter()),
                self._annotations(),
                " </body>",
                "</html>",
                "",
            ]
        )

    def _head(self) -> str:
        presentation = self.document.presentation
        lines = [" <head>"]
        for meta in presentation["meta"]:
            if meta.get("name") == "generator":
                meta = {**meta, "content": GENERATOR}
            lines.append(f"  <meta{attributes(meta)}>")
        lines.append(f"  <title>{escape(self.document.spec['documentTitle'])}</title>")
        lines.extend(f"  <link{attributes(link)}>" for link in presentation["links"])
        lines.extend(f"  <script{attributes(script)}></script>" for script in presentation["scripts"])
        lines.append(" </head>")
        return "\n".join(lines)

    def _header(self) -> str:
        spec = self.document.spec
        logo = self.document.presentation["logo"]
        updated = spec["updated"]
        metadata = "\n".join(self._metadata_entry(entry) for entry in spec["metadata"])
        return f"""  <div class="head">
   <a class="logo" href="{attr(logo["href"])}"><img{attributes(logo["image"])}></a>
   <hgroup>
    <h1 class="{attr(spec.get("titleClass", "no-ref p-name"))}" id="title">{escape(spec["title"])}</h1>
    <p id="subtitle">{escape(spec["status"])} — Last Updated <time class="dt-updated" datetime="{attr(updated["date"])}">{escape(updated["display"])}</time></p>
   </hgroup>
   <div data-fill-with="spec-metadata">
    <dl>
{metadata}
    </dl>
   </div>
   <div data-fill-with="warning"></div>
  </div>"""

    def _metadata_entry(self, entry: dict) -> str:
        lines = [f"     <dt>{self.inline(entry['label'])}"]
        for value in entry["values"]:
            lines.append(f"     <dd{attributes({'id': value.get('id')})}>{self.inline(value['content'])}")
        return "\n".join(lines)

    def _abstract(self) -> str:
        return "\n".join(
            [
                '  <div class="p-summary" data-fill-with="abstract">',
                '   <h2 class="heading no-num no-ref no-toc settled" id="abstract"><span class="content">Abstract</span></h2>',
                self.blocks(self.document.spec["abstract"]),
                "  </div>",
            ]
        )

    def _toc(self) -> str:
        return "\n".join(
            [
                '  <nav data-fill-with="table-of-contents" id="toc">',
                '   <h2 class="no-num no-ref no-toc" id="contents">Table of Contents</h2>',
                self._toc_list(self.document.toc_sections()),
                "  </nav>",
            ]
        )

    def _toc_list(self, sections: list[Section]) -> str:
        items = []
        for section in sections:
            number = section.number or ""
            link = (
                f'<a href="#{attr(section.id)}"><span class="secno">{escape(number)}</span> '
                f'<span class="content">{self.inline(section.title, linked=False)}</span></a>'
            )
            children = [child for child in section.children if child.in_toc]
            nested = self._toc_list(children) if children else ""
            items.append(f"<li>{link}{nested}")
        return f'<ol class="toc">{"".join(items)}</ol>'

    def _heading(self, section: Section) -> str:
        classes = (["algorithm"] if section.algorithm is not None else []) + ["heading"]
        classes += [flag for flag in SECTION_CLASS_ORDER if flag in section.flags] + ["settled"]
        if section.data.get("class"):
            classes.append(section.data["class"])
        heading_attributes = {"class": " ".join(classes)}
        if section.algorithm is not None:
            heading_attributes["data-algorithm"] = section.algorithm
        if section.number:
            heading_attributes["data-level"] = section.number
        heading_attributes.update(section.data.get("attrs", {}))
        heading_attributes["id"] = section.id
        secno = f'<span class="secno">{escape(section.number)}. </span>' if section.number else ""
        secno += "".join(f'<span class="bs-old-id" id="{attr(old_id)}"></span>' for old_id in section.data.get("oldIds", []))
        self.headings_linked = self.headings_linked or bool(section.number)
        self_link = f'<a class="self-link" href="#{attr(section.id)}"></a>' if self.headings_linked else ""
        tag = f"h{section.depth + 1}"
        return (
            f"<{tag}{attributes(heading_attributes)}>{secno}"
            f'<span class="content">{self.inline(section.title)}</span>{self_link}</{tag}>'
        )

    def _section(self, section: Section) -> str:
        parts = [self._heading(section), self.blocks(section.content)]
        parts.extend(self._section(child) for child in section.children)
        return "\n".join(part for part in parts if part)

    def _back_matter_section(self, section: Section) -> str:
        return self._generated_section(section) if section.generated else self._section(section)

    def _generated_section(self, section: Section) -> str:
        if section.generated == "index":
            return self._index(section)
        if section.generated == "references":
            return self._references(section)
        if section.generated == "idl-index":
            return self._idl_index(section)
        raise ValueError(f"Unknown generated section {section.generated!r}")

    def _child_title(self, section: Section, child_id: str) -> str:
        return next(plain_text(child.title) for child in section.children if child.id == child_id)

    def _back_matter_heading(self, tag: str, section_id: str, title: str) -> str:
        return (
            f'<{tag} class="heading no-num no-ref settled" id="{section_id}"><span class="content">{escape(title)}</span>'
            f'<a class="self-link" href="#{section_id}"></a></{tag}>'
        )

    def _index(self, section: Section) -> str:
        return "\n".join(
            [
                self._back_matter_heading("h2", section.id, plain_text(section.title)),
                self._back_matter_heading("h3", "index-defined-here", self._child_title(section, "index-defined-here")),
                f'<ul class="index">{self._local_index()}</ul>',
                self._back_matter_heading("h3", "index-defined-elsewhere", self._child_title(section, "index-defined-elsewhere")),
                f'<ul class="index">{self._external_index()}</ul>',
            ]
        )

    def _local_index(self) -> str:
        definitions = sorted(self.document.local_definitions(), key=lambda definition: index_sort_key(definition.text))
        items = []
        for text, group in groupby(definitions, key=lambda definition: definition.text):
            members = list(group)
            if len(members) == 1:
                [member] = members
                items.append(f'<li><a href="#{attr(member.id)}">{escape(text)}</a><span>, in §\u202f{escape(member.section_label)}</span>')
                continue
            entries = "".join(
                f'<li><a href="#{attr(member.id)}">{escape(member.disambiguation)}</a><span>, in §\u202f{escape(member.section_label)}</span>'
                for member in sorted(members, key=lambda member: member.disambiguation)
            )
            items.append(f"<li>{escape(text)}<ul>{entries}</ul>")
        return "".join(items)

    def _external_index(self) -> str:
        groups = []
        references = sorted(self.document.cross_references, key=lambda reference: reference["spec"].upper())
        for _, grouped in groupby(references, key=lambda reference: reference["spec"].upper()):
            members = list(grouped)
            key = members[0]["biblioKey"]
            ordered = sorted({(member["linkText"], member["term"]) for member in members})
            terms = "".join(f'<li><span class="dfn-paneled">{external_term(term)}</span>' for _, term in ordered)
            groups.append(f'<li><a data-link-type="biblio">[{escape(key)}]</a> defines the following terms:<ul>{terms}</ul>')
        return "".join(groups)

    def _idl_index(self, section: Section) -> str:
        blocks = [
            block
            for owner in self.document.walk()
            for block in iter_blocks(owner.content)
            if block["kind"] == "preformatted" and "idl" in block.get("class", "").split()
        ]
        listing = "\n\n".join(self.inline(as_index_listing(block["content"])).rstrip() for block in blocks)
        pre = self._wrap("pre", blocks[0], f"{listing}\n\n") if blocks else ""
        return "\n".join([self._back_matter_heading("h2", section.id, plain_text(section.title)), pre])

    def _annotations(self) -> str:
        return "\n".join(
            f"<details{attributes(annotation['attrs'])}><summary>{self.inline(annotation['summary'])}</summary></details>"
            for annotation in self.document.data.get("annotations", [])
        )

    def _references(self, section: Section) -> str:
        parts = [self._back_matter_heading("h2", section.id, plain_text(section.title))]
        for child in section.children:
            entries = [entry for entry in self.document.bibliography if entry["status"] == child.id]
            items = "".join(
                f'<dt id="biblio-{attr(entry["key"].lower())}">[{escape(entry["key"])}]<dd>{self._biblio_entry(entry)}'
                for entry in entries
            )
            parts.append(self._back_matter_heading("h3", child.id, plain_text(child.title)))
            parts.append(f"<dl>{items}</dl>")
        return "\n".join(parts)

    def _biblio_entry(self, entry: dict) -> str:
        if "content" in entry:
            return self.inline(entry["content"])
        url = attr(entry["url"])
        notes = "".join(f" {escape(note)}." for note in entry.get("notes", []))
        return (
            f'{escape(entry["authors"])}. <a href="{url}"><cite>{escape(entry["title"])}</cite></a>.'
            f'{notes} URL: <a href="{url}">{escape(entry["url"])}</a>'
        )

    def blocks(self, blocks: list[dict]) -> str:
        return "\n".join(self.block(block) for block in blocks)

    def block(self, block: dict) -> str:
        kind = block["kind"]
        if kind == "paragraph":
            return self._wrap("p", block, self.inline(block["content"]))
        if kind == "list":
            tag = "ol" if block["ordered"] else "ul"
            items = "".join(self._wrap("li", item, self.blocks(item["content"]), close=False) for item in block["items"])
            return self._wrap(tag, block, items)
        if kind == "definitionList":
            items = "".join(
                self._wrap("dt" if item["role"] == "term" else "dd", item, self.blocks(item["content"]), close=False)
                for item in block["items"]
            )
            return self._wrap("dl", block, items)
        if kind == "container":
            return self._wrap("div", block, self.blocks(block["content"]))
        if kind == "preformatted":
            return self._wrap("pre", block, self.inline(block["content"]))
        if kind == "table":
            return self._wrap("table", block, "".join(self._table_group(group) for group in block["groups"]))
        if kind == "rule":
            return self._wrap("hr", block, "", close=False)
        if kind == "element":
            if block["tag"] == "figure":
                self.figure_depth += 1
                rendered = self._wrap("figure", block, self.blocks(block["content"]))
                self.figure_depth -= 1
                return rendered
            return self._wrap(block["tag"], block, self.blocks(block["content"]))
        if kind == "inline":
            return self.inline(block["content"])
        if kind == "html":
            return block["html"]
        raise ValueError(f"Unknown block kind {kind!r}")

    def _table_group(self, group: dict) -> str:
        rows = "".join(
            self._wrap(
                "tr",
                row,
                "".join(self._wrap("th" if cell["header"] else "td", cell, self.blocks(cell["content"])) for cell in row["cells"]),
            )
            for row in group["rows"]
        )
        return self._wrap(group["group"], group, rows)

    def _wrap(self, tag: str, block: dict, inner: str, close: bool = True) -> str:
        classes = block.get("class", "")
        pairs = {"class": classes or None, "id": block.get("id")}
        if "note" in classes.split():
            pairs["role"] = "note"
        pairs.update(block.get("attrs", {}))
        self_link = f'<a class="self-link" href="#{attr(block["id"])}"></a>' if has_self_link(tag, block) and not self.figure_depth else ""
        closing = f"</{tag}>" if close else ""
        if tag == "details" and self_link and inner.startswith("<summary"):
            summary_end = inner.index("</summary>") + len("</summary>")
            return f"<{tag}{attributes(pairs)}>{inner[:summary_end]}{self_link}{inner[summary_end:]}{closing}"
        return f"<{tag}{attributes(pairs)}>{self_link}{inner}{closing}"

    def inline(self, nodes: list, linked: bool = True) -> str:
        return "".join(self._inline_node(node, linked) for node in nodes)

    def _inline_node(self, node, linked: bool = True) -> str:
        if isinstance(node, str):
            return escape(node, quote=False)
        kind = node["kind"]
        if not linked and kind in ("xref", "link"):
            return f"<span{attributes({'class': toc_class(node.get('class'))})}>{self.inline(node['content'], linked)}</span>"
        if kind == "xref":
            link_attributes = {"class": node.get("class"), "data-link-type": node["linkType"], "href": node["href"], "id": node.get("id"), **node.get("attrs", {})}
            return f"<a{attributes(link_attributes)}>{self.inline(node['content'], linked)}</a>"
        if kind == "link":
            return f"<a{attributes({'href': node['href'], **node.get('attrs', {})})}>{self.inline(node['content'], linked)}</a>"
        if kind == "sectionRef":
            target = self.document.section(node["target"])
            label = f"§ {target.number} " if target.number else "§ "
            return f'<a href="#{attr(target.id)}">{escape(label)}{self.inline(target.title)}</a>'
        if kind == "biblioRef":
            return self._biblio_ref(node["key"])
        if kind == "dfn":
            return self._dfn(node)
        if kind == "img":
            return f"<img{attributes(node['attrs'])}>"
        if kind == "br":
            return "<br>"
        if kind == "html":
            return node["html"]
        tag = node.get("tag", kind)
        return f"<{tag}{attributes(node.get('attrs', {}))}>{self.inline(node['content'], linked)}</{tag}>"

    def _biblio_ref(self, key: str) -> str:
        entry = self.document.biblio_entry(key)
        if entry is None:
            return f'<a data-link-type="biblio">[{escape(key)}]</a>'
        title = entry.get("title")
        href = f"#biblio-{entry['key'].lower()}"
        return f'<a{attributes({"data-link-type": "biblio", "href": href, "title": title})}>[{escape(key)}]</a>'

    def _dfn(self, node: dict) -> str:
        extra = dict(node.get("attrs", {}))
        dfn_attributes = {"class": " ".join(["dfn-paneled", *filter(None, [extra.pop("class", None)])]), "data-dfn-type": node["dfnType"]}
        if node.get("export") is True:
            dfn_attributes["data-export"] = ""
        elif node.get("export") is False:
            dfn_attributes["data-noexport"] = ""
        dfn_attributes.update(extra)
        dfn_attributes["id"] = node["id"]
        return f"<dfn{attributes(dfn_attributes)}>{self.inline(node['content'])}</dfn>"


SELF_LINKED_CLASSES = frozenset({"example", "issue", "XXX", "note"})
SELF_LINKED_TAGS = frozenset({"li", "dt"})


def has_self_link(tag: str, block: dict) -> bool:
    if not block.get("id"):
        return False
    return tag in SELF_LINKED_TAGS or bool(SELF_LINKED_CLASSES & set(block.get("class", "").split()))


LINKING_CLASSES = frozenset({"css", "idl-code"})


def toc_class(classes: str | None) -> str | None:
    kept = [name for name in (classes or "").split() if name not in LINKING_CLASSES]
    return " ".join(kept) or None


def as_index_listing(nodes: list) -> list:
    listing = []
    for node in nodes:
        if isinstance(node, str):
            listing.append(node)
        elif node["kind"] == "dfn":
            listing.append({"kind": "link", "href": f"#{node['id']}", "content": as_index_listing(node["content"])})
        elif "content" in node:
            listing.append({**node, "content": as_index_listing(node["content"])})
        else:
            listing.append(node)
    return listing


def index_sort_key(term: str) -> tuple:
    return (re.sub(r"[^a-z0-9]", "", term.lower()), term.lower(), term)


FOR_SUFFIX = re.compile(r"^(?P<term>.*) (?P<qualifier>\(for .*\))$")


def external_term(term: str) -> str:
    match = FOR_SUFFIX.match(term)
    if not match:
        return escape(term)
    return f"{escape(match.group('term'))} <small>{escape(match.group('qualifier'))}</small>"


def render(document: MrsDocument) -> str:
    return Renderer(document).render()
