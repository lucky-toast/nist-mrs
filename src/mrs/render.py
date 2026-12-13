from html import escape
from itertools import groupby

from mrs.document import MrsDocument, Section, plain_text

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
                *(self._generated_section(section) for section in self.document.generated_sections()),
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
    <h1 class="no-ref p-name" id="title">{escape(spec["title"])}</h1>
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
        heading_attributes = {"class": " ".join(classes)}
        if section.algorithm is not None:
            heading_attributes["data-algorithm"] = section.algorithm
        if section.number:
            heading_attributes["data-level"] = section.number
        heading_attributes["id"] = section.id
        secno = f'<span class="secno">{escape(section.number)}. </span>' if section.number else ""
        tag = f"h{section.depth + 1}"
        return (
            f"<{tag}{attributes(heading_attributes)}>{secno}"
            f'<span class="content">{self.inline(section.title)}</span>'
            f'<a class="self-link" href="#{attr(section.id)}"></a></{tag}>'
        )

    def _section(self, section: Section) -> str:
        parts = [self._heading(section), self.blocks(section.content)]
        parts.extend(self._section(child) for child in section.children)
        return "\n".join(part for part in parts if part)

    def _generated_section(self, section: Section) -> str:
        if section.generated == "index":
            return self._index(section)
        if section.generated == "references":
            return self._references(section)
        raise ValueError(f"Unknown generated section {section.generated!r}")

    def _child_title(self, section: Section, child_id: str) -> str:
        return next(plain_text(child.title) for child in section.children if child.id == child_id)

    def _back_matter_heading(self, tag: str, section_id: str, title: str) -> str:
        return (
            f'<{tag} class="heading no-num no-ref settled" id="{section_id}"><span class="content">{escape(title)}</span>'
            f'<a class="self-link" href="#{section_id}"></a></{tag}>'
        )

    def _index(self, section: Section) -> str:
        local = "".join(
            f'<li><a href="#{attr(entry.id)}">{self.inline(entry.content)}</a><span>, in § {escape(entry.section_label)}</span>'
            for entry in self.document.local_definitions()
        )
        groups = []
        references = sorted(self.document.cross_references, key=lambda reference: reference["biblioKey"])
        for key, members in groupby(references, key=lambda reference: reference["biblioKey"]):
            terms = "".join(
                f'<li><span class="dfn-paneled">{escape(term)}</span>'
                for term in sorted({member["term"] for member in members}, key=index_sort_key)
            )
            groups.append(f'<li><a data-link-type="biblio">[{escape(key)}]</a> defines the following terms:<ul>{terms}</ul>')
        return "\n".join(
            [
                self._back_matter_heading("h2", section.id, plain_text(section.title)),
                self._back_matter_heading("h3", "index-defined-here", self._child_title(section, "index-defined-here")),
                f'<ul class="index">{local}</ul>',
                self._back_matter_heading("h3", "index-defined-elsewhere", self._child_title(section, "index-defined-elsewhere")),
                f'<ul class="index">{"".join(groups)}</ul>',
            ]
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
            return self._paragraph(block)
        if kind == "list":
            tag = "ol" if block["ordered"] else "ul"
            items = "".join(f"<li>{self.blocks(item['content'])}" for item in block["items"])
            return f"<{tag}{attributes({'class': block.get('class')})}>{items}</{tag}>"
        if kind == "definitionList":
            items = "".join(
                f"<{'dt' if item['role'] == 'term' else 'dd'}>{self.blocks(item['content'])}" for item in block["items"]
            )
            return f"<dl>{items}</dl>"
        if kind == "container":
            return f"<div{attributes({'class': block.get('class'), 'id': block.get('id')})}>{self.blocks(block['content'])}</div>"
        if kind == "inline":
            return self.inline(block["content"])
        if kind == "html":
            return block["html"]
        raise ValueError(f"Unknown block kind {kind!r}")

    def _paragraph(self, block: dict) -> str:
        variant = block.get("variant")
        paragraph_attributes = {
            "class": variant,
            "id": block.get("id"),
            "role": "note" if variant == "note" else None,
        }
        self_link = f'<a class="self-link" href="#{attr(block["id"])}"></a>' if block.get("id") and variant == "example" else ""
        return f"<p{attributes(paragraph_attributes)}>{self_link}{self.inline(block['content'])}</p>"

    def inline(self, nodes: list, linked: bool = True) -> str:
        return "".join(self._inline_node(node, linked) for node in nodes)

    def _inline_node(self, node, linked: bool = True) -> str:
        if isinstance(node, str):
            return escape(node, quote=False)
        kind = node["kind"]
        if not linked and kind in ("xref", "link"):
            return f"<span>{self.inline(node['content'], linked)}</span>"
        if kind == "xref":
            link_attributes = {"class": node.get("class"), "data-link-type": node["linkType"], "href": node["href"]}
            return f"<a{attributes(link_attributes)}>{self.inline(node['content'])}</a>"
        if kind == "link":
            link_attributes = {key: node.get(key) for key in ("href", "id", "rel", "hreflang", "lang", "title")}
            return f"<a{attributes(link_attributes)}>{self.inline(node['content'])}</a>"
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
        return f"<{kind}{attributes(node.get('attrs', {}))}>{self.inline(node['content'], linked)}</{kind}>"

    def _biblio_ref(self, key: str) -> str:
        entry = self.document.biblio_entry(key)
        if entry is None:
            return f'<a data-link-type="biblio">[{escape(key)}]</a>'
        title = entry.get("title")
        return f'<a{attributes({"data-link-type": "biblio", "href": f"#biblio-{key.lower()}", "title": title})}>[{escape(key)}]</a>'

    def _dfn(self, node: dict) -> str:
        dfn_attributes = {"class": "dfn-paneled", "data-dfn-type": node["dfnType"]}
        if node.get("export") is True:
            dfn_attributes["data-export"] = ""
        elif node.get("export") is False:
            dfn_attributes["data-noexport"] = ""
        dfn_attributes.update(node.get("attrs", {}))
        dfn_attributes["id"] = node["id"]
        return f"<dfn{attributes(dfn_attributes)}>{self.inline(node['content'])}</dfn>"


def index_sort_key(term: str) -> tuple:
    return (term.lower(), term)


def render(document: MrsDocument) -> str:
    return Renderer(document).render()
