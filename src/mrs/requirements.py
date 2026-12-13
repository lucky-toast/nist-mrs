import re
from html import escape

from mrs.document import MrsDocument, Section, plain_text

NON_NORMATIVE_VARIANTS = ("note", "example", "big-issue", "issue", "XXX")
NON_NORMATIVE_SECTIONS = ("introduction", "acknowledgments", "ipr", "conformance")
KEYWORD = re.compile(r"\b(must not|must|should not|should|may|required|optional)\b", re.IGNORECASE)
LEVEL_ORDER = ("MUST NOT", "MUST", "SHOULD NOT", "SHOULD", "MAY")
KEYWORD_LEVEL = {"required": "MUST", "optional": "MAY"}
DOCUMENT_MODES = {
    "https://dom.spec.whatwg.org/#concept-document-quirks": "quirks",
    "https://dom.spec.whatwg.org/#concept-document-limited-quirks": "limited-quirks",
    "https://dom.spec.whatwg.org/#concept-document-no-quirks": "no-quirks",
}
MODE_CONNECTOR = re.compile(r"^\s*(,|and|or|, and|, or)?\s*$")


def document_mode_condition(content: list) -> dict | None:
    if not content or not isinstance(content[0], str) or content[0].strip() != "In":
        return None
    modes = []
    for node in content[1:]:
        if isinstance(node, dict) and node.get("kind") == "xref" and node["href"] in DOCUMENT_MODES:
            modes.append(DOCUMENT_MODES[node["href"]])
        elif isinstance(node, str) and MODE_CONNECTOR.match(node):
            continue
        elif isinstance(node, str) and node.startswith(",") and modes:
            break
        else:
            return None
    if not modes:
        return None
    return {
        "kind": "comparison",
        "op": "in",
        "left": {
            "kind": "ref",
            "scope": "context",
            "name": "DOCUMENT_MODE",
            "href": "https://dom.spec.whatwg.org/#concept-document-mode",
            "expectedType": "string",
            "cardinality": "one",
            "description": "The mode of the document being rendered.",
        },
        "right": {"kind": "literal", "value": modes, "valueType": "string", "cardinality": "many"},
        "returnType": "boolean",
        "typeCoercion": "none",
        "missingBehavior": "false",
        "collectionSemantics": "rightCollection",
        "description": f"Applies when the document is in {join_words(modes, 'or')} mode.",
    }


def join_words(words: list[str], conjunction: str) -> str:
    if len(words) <= 2:
        return f" {conjunction} ".join(words)
    return f"{', '.join(words[:-1])}, {conjunction} {words[-1]}"


def level_of(keywords: list[str]) -> str:
    levels = {KEYWORD_LEVEL.get(keyword.lower(), keyword.upper()) for keyword in keywords}
    return next(level for level in LEVEL_ORDER if level in levels)


def _normative_paragraphs(blocks: list[dict], inherited_condition: dict | None = None):
    for block in blocks:
        kind = block["kind"]
        if kind == "paragraph" and not set(block.get("class", "").split()) & set(NON_NORMATIVE_VARIANTS):
            yield block["content"], inherited_condition
        elif kind == "inline":
            yield block["content"], inherited_condition
        elif kind == "list":
            for item in block["items"]:
                yield from _normative_paragraphs(item["content"], inherited_condition)
        elif kind == "container" and not set(block.get("class", "").split()) & set(NON_NORMATIVE_VARIANTS):
            yield from _normative_paragraphs(block["content"], inherited_condition)


def _is_normative(section: Section) -> bool:
    node = section
    while node is not None:
        if node.id in NON_NORMATIVE_SECTIONS or node.generated:
            return False
        node = node.parent
    return True


def extract_requirements(document: MrsDocument) -> list[dict]:
    requirements = []
    for section in document.walk():
        if not _is_normative(section):
            continue
        counter = 0
        for content, _ in _normative_paragraphs(section.content):
            statement = " ".join(plain_text(content).split())
            keywords = [match.group(1).lower() for match in KEYWORD.finditer(statement)]
            if not keywords:
                continue
            counter += 1
            requirement = {
                "id": f"req-{section.id}-{counter}",
                "section": section.id,
                "level": level_of(keywords),
                "keywords": sorted(set(keywords), key=keywords.index),
                "statement": statement,
            }
            condition = document_mode_condition(content)
            if condition:
                requirement["appliesWhen"] = condition
            requirements.append(requirement)
    return requirements


def describe_expression(expression: dict) -> str:
    kind = expression["kind"]
    if kind == "literal":
        value = expression["value"]
        return "{" + ", ".join(map(str, value)) + "}" if isinstance(value, list) else str(value)
    if kind == "ref":
        return expression.get("name") or expression.get("path", "?")
    if kind == "comparison":
        symbols = {"eq": "=", "ne": "≠", "gt": ">", "lt": "<", "gte": "≥", "lte": "≤", "in": "∈"}
        right = f" {describe_expression(expression['right'])}" if "right" in expression else ""
        return f"{describe_expression(expression['left'])} {symbols.get(expression['op'], expression['op'])}{right}"
    if kind == "logical":
        if expression["op"] == "not":
            return f"not ({describe_expression(expression['args'][0])})"
        return f" {expression['op']} ".join(f"({describe_expression(arg)})" for arg in expression["args"])
    raise ValueError(f"Unknown expression kind {kind!r}")


def render_requirements(document: MrsDocument, spec_href: str) -> str:
    rows = []
    for requirement in document.requirements:
        section = document.section(requirement["section"])
        label = f"§ {section.number} " if section.number else "§ "
        condition = requirement.get("appliesWhen")
        condition_html = (
            f"<code>{escape(describe_expression(condition))}</code><br><small>{escape(condition.get('description', ''))}</small>"
            if condition
            else "Always"
        )
        rows.append(
            f"""<tr id="{escape(requirement['id'])}">
<td><a href="{escape(spec_href)}#{escape(section.id)}">{escape(label + plain_text(section.title))}</a></td>
<td class="level">{escape(requirement['level'])}</td>
<td>{condition_html}</td>
<td>{escape(requirement['statement'])}</td>
</tr>"""
        )
    title = f"{document.spec['title']}: normative requirements"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
body {{ font: 16px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 70rem; padding: 0 1rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: .5rem; text-align: start; vertical-align: top; }}
th {{ background: #f3f3f3; }}
td.level {{ font-weight: 600; white-space: nowrap; }}
</style>
</head>
<body>
<h1>{escape(title)}</h1>
<p>{len(document.requirements)} requirements generated from the machine-readable specification.</p>
<table>
<thead><tr><th>Section</th><th>Level</th><th>Applies when</th><th>Statement</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table>
</body>
</html>
"""
