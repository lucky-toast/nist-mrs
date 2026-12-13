import json
from collections import defaultdict
from html import escape

from mrs.completeness import CompletenessReport
from mrs.source import SourceSpec

OPERATORS = {"eq": "=", "ne": "≠", "lt": "<", "lte": "≤", "gt": ">", "gte": "≥", "in": "∈", "notIn": "∉", "isA": "is a", "startsWith": "starts with", "contains": "contains"}
UNARY = {"isNull": "is null", "notNull": "is not null", "isEmpty": "is empty", "notEmpty": "is not empty"}
MATH = {"add": "+", "subtract": "−", "multiply": "×", "divide": "÷", "modulo": "mod", "power": "^"}

STYLE = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#111418);--panel:light-dark(#f6f7f9,#1a1e24);--ink:light-dark(#14110f,#e8e6e3);--muted:light-dark(#5b5f66,#a4a9b0);--line:light-dark(#d9dce1,#30353c);--accent:light-dark(#1d2bd8,#8f9bff);--warn:light-dark(#9a3b00,#ffb37a)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
main{max-width:84rem;margin:0 auto;padding:2rem 1rem}h1{font-size:1.9rem;line-height:1.15;margin:0 0 .25rem}h2{margin-top:2.5rem;border-bottom:1px solid var(--line);padding-bottom:.25rem}
a{color:var(--accent)}.muted{color:var(--muted)}table{border-collapse:collapse}th,td{border:1px solid var(--line);padding:.35rem .5rem;text-align:start;vertical-align:top}
.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:1rem;border-top:1px solid var(--line);padding:.9rem 0}
.record{background:var(--panel);border-radius:.4rem;padding:.6rem .8rem}.record dl{display:grid;grid-template-columns:6.5rem 1fr;gap:.2rem .6rem;margin:.4rem 0 0}.record dt{color:var(--muted)}.record dd{margin:0}
.level{font:600 12px/1 ui-monospace,monospace;padding:.2rem .4rem;border:1px solid currentColor;border-radius:.25rem;margin-inline-end:.4rem}
.id{font:12px/1.4 ui-monospace,monospace;color:var(--muted)}code{font:13px/1.4 ui-monospace,monospace;overflow-wrap:anywhere}
blockquote{margin:0 0 .5rem;padding:.4rem .8rem;border-inline-start:3px solid var(--line)}ul.effects{margin:0;padding-inline-start:1.1rem}
.uncaptured{border-inline-start:3px solid var(--warn);padding:.4rem .8rem;margin:.4rem 0;color:var(--warn)}
@media (max-width:52rem){.pair{grid-template-columns:1fr}}
"""


def expression(node: dict) -> str:
    kind = node["kind"]
    if kind == "literal":
        return str(node["value"]) if node.get("valueType") in ("codePoint", "byte", "state") else json.dumps(node["value"], ensure_ascii=False)
    if kind == "ref":
        return node["path"]
    if kind == "call":
        return f"{node['function']}({', '.join(expression(arg) for arg in node['args'])})"
    if kind == "comparison":
        if node["op"] in UNARY:
            return f"{expression(node['left'])} {UNARY[node['op']]}"
        return f"{expression(node['left'])} {OPERATORS[node['op']]} {expression(node['right'])}"
    if kind == "logical":
        if node["op"] == "not":
            return f"not ({expression(node['args'][0])})"
        return f" {node['op']} ".join(f"({expression(arg)})" if arg["kind"] == "logical" else expression(arg) for arg in node["args"])
    if node["op"] == "length":
        return f"length({expression(node['args'][0])})"
    return f" {MATH[node['op']]} ".join(expression(arg) for arg in node["args"])


class ReviewPage:
    def __init__(self, document: dict, source: SourceSpec, report: CompletenessReport):
        self.document = document
        self.source = source
        self.report = report
        self.base = document["spec"]["url"]
        self.concepts = {concept["id"]: concept for concept in document["concepts"]}
        self.classes = {entry["id"]: entry for entry in document["conformanceClasses"]}

    def link(self, anchor: str, text: str) -> str:
        return f'<a href="{escape(self.base)}#{escape(anchor)}">{escape(text)}</a>'

    def render(self) -> str:
        spec = self.document["spec"]
        by_section = defaultdict(list)
        for requirement in self.document["requirements"]:
            by_section[requirement["section"]].append(requirement)
        missing = defaultdict(list)
        for capture in self.report.captures.values():
            for unit in capture.missing:
                missing[unit.section].append(unit)
        sections = [
            self._section(section, by_section[section.id], missing[section.id])
            for section in self.source.sections.values()
            if by_section[section.id] or missing[section.id]
        ]
        summary = "".join(f"<tr><td>{escape(label)}</td><td>{escape(value.strip())}</td></tr>" for label, value in self.report.rows())
        return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(spec['title'])}: requirements review</title>
<style>{STYLE}</style>
</head>
<body>
<main>
<h1>{escape(spec['title'])}: requirements review</h1>
<p class="muted">Each requirement record on the left is rendered from the MRS alone. The spec text it cites is on the right, with a link to the original. Spec text that no record captures is flagged in its section. Review it with the <a href="https://github.com/lucky-toast/nist-mrs/blob/main/docs/REVIEW-CHECKLIST.md">review checklist</a>.</p>
<table><tbody>{summary}<tr><td>Requirement records</td><td>{self.report.requirements}</td></tr><tr><td>Concepts</td><td>{self.report.concepts}</td></tr></tbody></table>
{self._concepts()}
{''.join(sections)}
</main>
</body>
</html>
"""

    def _section(self, section, requirements: list[dict], missing: list) -> str:
        pairs = "".join(self._pair(requirement) for requirement in requirements)
        flags = "".join(f'<p class="uncaptured">Not captured ({escape(unit.kind)}): {escape(unit.text)}</p>' for unit in missing)
        heading = f"{section.number} {section.title}".strip()
        return f'<section id="{escape(section.id)}"><h2>{self.link(section.id, heading)}</h2>{pairs}{flags}</section>'

    def _pair(self, requirement: dict) -> str:
        subject = self.concepts.get(requirement["subject"])
        subject_html = self.link(subject["anchor"], subject["name"]) if subject else escape(requirement["subject"])
        rows = [
            ("Applies to", f"{subject_html} <span class=\"muted\">· {escape(self.classes.get(requirement['conformanceClass'], {}).get('name', requirement['conformanceClass']))}</span>"),
        ]
        if "condition" in requirement:
            condition = requirement["condition"]
            formula = f"<br><code>{escape(expression(condition['expression']))}</code>" if "expression" in condition else ""
            rows.append(("When", f"{escape(condition['summary'])}{formula}"))
        effects = "".join(self._effect(effect) for effect in requirement["effects"])
        rows.append(("Then", f'<ul class="effects">{effects}</ul>'))
        details = "".join(f"<dt>{label}</dt><dd>{value}</dd>" for label, value in rows)
        basis = "keyword" if requirement["levelBasis"] == "keyword" else "algorithm"
        quotes = "".join(self._quote(requirement, citation) for citation in requirement["sources"])
        return f"""<div class="pair" id="{escape(requirement['id'])}" data-requirement>
<div class="record"><span class="level" title="{basis}">{escape(requirement['level'])}</span><span class="id">{escape(requirement['id'])}</span><dl>{details}</dl></div>
<div class="original">{quotes}</div>
</div>"""

    def _effect(self, effect: dict) -> str:
        extras = []
        if "target" in effect:
            extras.append(f"target <code>{escape(effect['target'])}</code>")
        if "value" in effect:
            extras.append(f"value <code>{escape(expression(effect['value']))}</code>")
        if "error" in effect:
            extras.append(f"error <code>{escape(effect['error'])}</code>")
        suffix = f' <span class="muted">({"; ".join(extras)})</span>' if extras else ""
        return f"<li><strong>{escape(effect['kind'])}</strong>: {escape(effect['summary'])}{suffix}</li>"

    def _quote(self, requirement: dict, citation: dict) -> str:
        anchor = citation.get("anchor", requirement["section"])
        step = f"step {escape(citation['step'])} · " if "step" in citation else ""
        return f'<blockquote>{escape(citation["quote"])}<br><span class="muted">{step}{self.link(anchor, "#" + anchor)}</span></blockquote>'

    def _concepts(self) -> str:
        rows = []
        for concept in self.document["concepts"]:
            parts = []
            for key in ("fields", "values", "members", "inputs"):
                items = concept.get(key, [])
                if items:
                    names = ", ".join(escape(item["name"]) + (f" <span class=\"muted\">{escape(item['type'])}</span>" if item.get("type") else "") for item in items)
                    parts.append(f"<div><span class=\"muted\">{key}:</span> {names}</div>")
            if "output" in concept:
                parts.append(f"<div><span class=\"muted\">output:</span> {escape(concept['output'])}</div>")
            rows.append(f"<tr id=\"concept-{escape(concept['id'])}\"><td>{self.link(concept['anchor'], concept['name'])}</td><td>{escape(concept['kind'])}</td><td>{escape(concept['description'])}{''.join(parts)}</td></tr>")
        return f"<h2>Concepts</h2><table><thead><tr><th>Concept</th><th>Kind</th><th>Definition</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"


def render_review(document: dict, source: SourceSpec, report: CompletenessReport) -> str:
    return ReviewPage(document, source, report).render()
