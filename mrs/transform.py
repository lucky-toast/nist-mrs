import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path

COMPARISON_SYMBOLS = {
    "eq": "=",
    "ne": "≠",
    "gt": "&gt;",
    "lt": "&lt;",
    "gte": "≥",
    "lte": "≤",
    "contains": "contains",
    "in": "in",
    "intersects": "intersects",
    "containsAny": "contains any of",
    "matches": "matches",
    "matchesAny": "matches any of",
    "isSubsetOf": "is a subset of",
}
INFIX_MATH = {"add": "+", "subtract": "−", "multiply": "×", "divide": "÷", "modulo": "mod"}
ROUNDING_DETAILS = ("unit", "scale", "multipleOf", "rounding")


def slug(text):
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", str(text)).strip("-")


def field_key(field):
    return field.get("id") or field.get("startId")


def field_label(field):
    if "id" in field:
        return field["id"]
    return f"{field['startId']}–{field['endId']}"


class Renderer:
    def __init__(self, document):
        self.document = document
        self.encodings = {encoding["id"]: encoding for encoding in document.get("encodings", [])}
        self.catalog = {function["name"]: function for function in document.get("evaluatorCatalog", [])}
        self.patterns = document.get("patterns", {})
        self.tables = {table["id"]: table for table in document.get("tables", [])}
        self.anchors = {}
        self.index_anchors()
        self.link_pattern = self.build_link_pattern()

    def index_anchors(self):
        for record in self.document["recordTypes"]:
            self.anchors[f"Type-{record['id']}"] = f"type-{slug(record['id'])}"
            for field in self.fields_of(record):
                anchor = f"field-{slug(field_key(field))}"
                self.anchors[field_key(field)] = anchor
                for item in self.items_of(field):
                    if "mnemonic" in item:
                        self.anchors[f"{field_key(field)}:{item['mnemonic']}"] = f"{anchor}-{slug(item['mnemonic'])}"
        for table_id in self.tables:
            self.anchors[f"Table {table_id}"] = f"table-{slug(table_id)}"

    def build_link_pattern(self):
        if not self.anchors:
            return None
        keys = sorted(self.anchors, key=len, reverse=True)
        return re.compile(r"(?<![\w.])(" + "|".join(re.escape(escape(key)) for key in keys) + r")(?![\w])")

    @staticmethod
    def fields_of(record):
        for entry in record.get("fields", []):
            if "fields" in entry and "mnemonic" not in entry:
                yield from entry["fields"]
            else:
                yield entry

    @staticmethod
    def items_of(field):
        for subfield in field.get("subfields", []):
            for entry in subfield["informationItems"]:
                if entry.get("type") == "informationItemSet":
                    yield from entry["informationItems"]
                else:
                    yield entry

    def text(self, value):
        escaped = escape(str(value))
        if self.link_pattern is None:
            return escaped
        reverse = {escape(key): anchor for key, anchor in self.anchors.items()}
        return self.link_pattern.sub(lambda match: f'<a href="#{reverse[match.group(1)]}">{match.group(1)}</a>', escaped)

    def code(self, value):
        return f'<code>{escape(self.literal_text(value))}</code>'

    @staticmethod
    def literal_text(value):
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False)

    def note(self, value):
        return f'<span class="note">{self.text(value)}</span>' if value else ""

    def annotations(self, pairs):
        shown = [f"{escape(name)}: {escape(self.literal_text(value))}" for name, value in pairs]
        return f' <span class="semantics">[{"; ".join(shown)}]</span>' if shown else ""

    def tooltip(self, node, skip):
        details = {key: value for key, value in node.items() if key not in skip}
        return escape(json.dumps(details, ensure_ascii=False), quote=True)

    def expression(self, node, nested=False):
        kind = node.get("kind")
        if kind == "literal":
            return self.literal_expression(node)
        if kind == "ref":
            return self.reference_expression(node)
        if kind == "call":
            return self.call_expression(node)
        if kind == "comparison":
            return self.comparison_expression(node)
        if kind == "logical":
            rendered = self.logical_expression(node)
            return f"({rendered})" if nested and node["op"] != "not" else rendered
        if kind == "math":
            rendered = self.math_expression(node)
            return f"({rendered})" if nested and node["op"] in INFIX_MATH else rendered
        return self.code(node)

    def literal_expression(self, node):
        value = node["value"]
        if isinstance(value, list):
            body = ", ".join(escape(self.literal_text(item)) for item in value)
            text = f"{{{body}}}"
        elif isinstance(value, str):
            text = escape(json.dumps(value, ensure_ascii=False))
        else:
            text = escape(self.literal_text(value))
        return f'<span class="literal" title="{self.tooltip(node, {"kind", "value"})}">{text}</span>'

    def reference_expression(self, node):
        if "fieldId" in node:
            target = node["fieldId"] + (f":{node['mnemonic']}" if "mnemonic" in node else "")
        else:
            target = node.get("mnemonic") or node.get("name") or node.get("path")
        anchor = self.anchors.get(target)
        label = f"${escape(target)}"
        rendered = f'<a href="#{anchor}">{label}</a>' if anchor else label
        occurrence = node.get("occurrence", "current")
        if occurrence == "indexed":
            index = node["index"]
            index_text = self.expression(index) if isinstance(index, dict) else escape(str(index))
            rendered = f"{rendered}[{index_text}]"
        elif occurrence != "current":
            rendered = f"{occurrence}({rendered})"
        value = node.get("value", "logical")
        if value != "logical":
            rendered = f"{value}({rendered})"
        if "encodingId" in node:
            rendered = f"{rendered}@{escape(node['encodingId'])}"
        if "defaultWhenMissing" in node:
            rendered = f"{rendered} ?? {escape(self.literal_text(node['defaultWhenMissing']))}"
        return f'<span class="ref" title="{self.tooltip(node, {"kind"})}">{rendered}</span>'

    def call_expression(self, node):
        name = escape(node["name"])
        if node["name"] in self.catalog:
            name = f'<a href="#function-{slug(node["name"])}">{name}</a>'
        args = ", ".join(self.expression(arg) for arg in node["args"])
        extras = [("onMissing", node["onMissing"])] if node.get("onMissing", "error") != "error" else []
        return f'<span class="call" title="{self.tooltip(node, {"kind", "name", "args"})}">{name}({args})</span>{self.annotations(extras)}'

    def comparison_expression(self, node):
        left = self.expression(node["left"], nested=True)
        if node["op"] in ("exists", "isEmpty"):
            body = f"{left} {'exists' if node['op'] == 'exists' else 'is empty'}"
        else:
            body = f"{left} {COMPARISON_SYMBOLS[node['op']]} {self.expression(node['right'], nested=True)}"
        extras = []
        if node.get("missingBehavior", "false") != "false":
            extras.append(("missing", node["missingBehavior"]))
        if node.get("typeCoercion", "none") != "none":
            extras.append(("coercion", node["typeCoercion"]))
        if node.get("collectionSemantics", "scalar") != "scalar":
            extras.append(("collections", node["collectionSemantics"]))
        return f'<span class="comparison" title="{self.tooltip(node, {"kind", "left", "right"})}">{body}</span>{self.annotations(extras)}'

    def logical_expression(self, node):
        args = [self.expression(arg, nested=True) for arg in node["args"]]
        if node["op"] == "not":
            body = f'<span class="keyword">NOT</span> ({args[0]})'
        else:
            body = f' <span class="keyword">{node["op"].upper()}</span> '.join(args)
        extras = [("shortCircuit", False)] if node.get("shortCircuit", True) is False else []
        return body + self.annotations(extras)

    def math_expression(self, node):
        args = [self.expression(arg, nested=True) for arg in node["args"]]
        if node["op"] in INFIX_MATH:
            body = f" {INFIX_MATH[node['op']]} ".join(args)
        else:
            body = f"{node['op']}({', '.join(args)})"
        body = f'<span class="math" title="{self.tooltip(node, {"kind", "op", "args"})}">{body}</span>'
        extras = []
        if "roundingMode" in node:
            extras.append(("rounding", node["roundingMode"]))
        if node.get("divisionBehavior", "errorOnDivideByZero") != "errorOnDivideByZero":
            extras.append(("division", node["divisionBehavior"]))
        return body + self.annotations(extras)

    def value_constraint(self, constraint):
        parts = []
        if "fixed" in constraint:
            parts.append(self.code(constraint["fixed"]))
        if "min" in constraint and "max" in constraint:
            parts.append(f"{self.code(constraint['min'])} to {self.code(constraint['max'])}")
        elif "min" in constraint:
            parts.append(f"≥ {self.code(constraint['min'])}")
        elif "max" in constraint:
            parts.append(f"≤ {self.code(constraint['max'])}")
        if "allowedValues" in constraint:
            parts.append(" or ".join(self.code(value) for value in constraint["allowedValues"]))
        if "patternRef" in constraint:
            name = constraint["patternRef"]
            parts.append(f'matches pattern <a href="#pattern-{slug(name)}">{escape(name)}</a>')
        if "tableRef" in constraint:
            reference = constraint["tableRef"]
            column = f", column {escape(reference['column'])}" if "column" in reference else ""
            parts.append(f'a value from <a href="#table-{slug(reference["table"])}">Table {escape(reference["table"])}</a>{column}')
        details = [(key, constraint[key]) for key in ROUNDING_DETAILS if key in constraint]
        line = "; ".join(parts) + self.annotations(details)
        description = f'<div class="note">({self.text(constraint["description"])})</div>' if "description" in constraint else ""
        return f'<div class="result">{line}{description}</div>'

    def condition_value(self, condition):
        badge = f'<span class="badge badge-{slug(condition["type"]).lower()}">{escape(condition["type"])}</span>'
        description = f' {self.note(condition["description"])}' if "description" in condition else ""
        return f'<div class="result">{badge}{description}</div>'

    def occurrence_value(self, occurrence):
        if "dynamicFixed" in occurrence:
            body = f'exactly {self.expression(occurrence["dynamicFixed"])}'
        else:
            body = self.count_range(occurrence)
        description = f' {self.note(occurrence["description"])}' if "description" in occurrence else ""
        return f'<div class="result">{body}{description}</div>'

    def count_range(self, count):
        if "fixed" in count:
            return self.code(count["fixed"])
        if "max" in count:
            return f"{self.code(count['min'])} to {self.code(count['max'])}"
        return f"{self.code(count['min'])} or more"

    def conditional(self, node, render_result):
        lines = []
        if "description" in node:
            lines.append(f'<p class="note">{self.text(node["description"])}</p>')
        for index, case in enumerate(node["cases"]):
            keyword = "IF" if index == 0 else "ELSE IF"
            lines.append(f'<div class="case"><span class="keyword">{keyword}</span> {self.expression(case["when"])} <span class="keyword">THEN</span></div>')
            lines.append(f'<div class="case-result">{render_result(case["result"])}</div>')
        lines.append(f'<div class="case"><span class="keyword">ELSE</span> {escape(node["onNoMatch"])} <span class="semantics">[evaluation: {escape(node["evaluation"])}]</span></div>')
        return f'<div class="conditional">{"".join(lines)}</div>'

    def condition(self, node):
        if node.get("kind") == "conditional":
            return self.conditional(node, self.condition_value)
        return self.condition_value(node)

    def occurrence(self, node):
        if node.get("kind") == "conditional":
            return self.conditional(node, self.occurrence_value)
        return self.occurrence_value(node)

    def constraints(self, node):
        parts = []
        if "description" in node:
            parts.append(f'<p class="note">{self.text(node["description"])}</p>')
        if "value" in node:
            parts.append(self.value_constraint(node["value"]))
        if "conditionalValue" in node:
            parts.append(self.conditional(node["conditionalValue"], self.value_constraint))
        return "".join(parts)

    def figures(self, figures):
        rendered = []
        for entry in figures:
            figure = entry["figure"]
            anchor = f' id="figure-{slug(figure["id"])}"' if "id" in figure else ""
            image = f'<img src="{escape(figure["src"], quote=True)}" alt="{escape(figure["caption"], quote=True)}">' if "src" in figure else ""
            description = f'<p class="note">{self.text(figure["description"])}</p>' if "description" in figure else ""
            rendered.append(f'<figure{anchor}>{image}<figcaption>{self.text(figure["caption"])}</figcaption>{description}</figure>')
        return "".join(rendered)

    def property_rows(self, node):
        rows = []
        if "condition" in node:
            rows.append(("Condition", self.condition(node["condition"])))
        if "occurrence" in node:
            rows.append(("Occurrence", self.occurrence(node["occurrence"])))
        if "position" in node:
            rows.append(("Position", self.code(node["position"])))
        if "constraints" in node:
            rows.append(("Value", self.constraints(node["constraints"])))
        if "figures" in node:
            rows.append(("Figures", self.figures(node["figures"])))
        if "notes" in node:
            rows.append(("Notes", self.text(node["notes"])))
        return rows

    def property_table(self, rows):
        if not rows:
            return ""
        body = "".join(f'<tr><th scope="row">{escape(name)}</th><td>{value}</td></tr>' for name, value in rows)
        return f'<table class="properties">{body}</table>'

    def representations(self, representations):
        rows = []
        for encoding_id, representation in representations.items():
            encoding = self.encodings.get(encoding_id, {})
            heading = escape(encoding.get("name", encoding_id))
            parts = []
            if "description" in encoding or "notes" in encoding:
                notes = f' <span class="note">({escape(encoding["notes"])})</span>' if "notes" in encoding else ""
                parts.append(f'<p>{escape(encoding.get("description", ""))}{notes}</p>')
            if "description" in representation:
                parts.append(f'<p>{self.text(representation["description"])}</p>')
            for path in representation.get("paths", []):
                segments = " / ".join(f"<code>{escape(segment)}</code>" for segment in path["path"].split("/"))
                counts = ""
                if "minCount" in path or "maxCount" in path:
                    counts = f' <span class="note">(Occurrence: {path.get("minCount", 0)} to {path.get("maxCount", "unbounded")})</span>'
                parts.append(f'<div class="path">{segments}{counts}</div>')
            if "syntax" in representation:
                parts.append(self.syntax(representation["syntax"]))
            rows.append((heading, "".join(parts)))
        body = "".join(f'<tr><th scope="row">{name}</th><td>{value}</td></tr>' for name, value in rows)
        return f'<table class="representations"><caption>Element representations</caption>{body}</table>'

    def syntax(self, syntax):
        rows = []
        if "wireType" in syntax:
            rows.append(("Wire type", self.code(syntax["wireType"])))
        if "contentEncoding" in syntax:
            rows.append(("Content encoding", self.code(syntax["contentEncoding"])))
        if "characterType" in syntax:
            rows.append(("Data type", self.code(syntax["characterType"])))
        if "format" in syntax:
            formats = syntax["format"] if isinstance(syntax["format"], list) else [syntax["format"]]
            rows.append(("Format", " or ".join(self.code(value) for value in formats)))
        if "length" in syntax:
            length = syntax["length"]
            unit = f" ({escape(syntax['lengthUnit'])})" if "lengthUnit" in syntax else ""
            description = f' {self.note(length["description"])}' if "description" in length else ""
            rows.append((f"Length{unit}", self.count_range(length) + description))
        elif "lengthUnit" in syntax:
            rows.append(("Length unit", self.code(syntax["lengthUnit"])))
        if "description" in syntax:
            rows.append(("Syntax notes", self.note(syntax["description"])))
        if "notes" in syntax:
            rows.append(("Notes", self.note(syntax["notes"])))
        body = "".join(f'<tr><th scope="row">{escape(name)}</th><td>{value}</td></tr>' for name, value in rows)
        return f'<table class="syntax"><caption>Syntax</caption>{body}</table>'

    def presence_assertion(self, assertion):
        bound = f"at least {assertion['minPresent']}"
        if "maxPresent" in assertion:
            bound += f" and at most {assertion['maxPresent']}"
        if "mnemonics" in assertion:
            selection = ", ".join(f"<code>{escape(m)}</code>" for m in assertion["mnemonics"])
        else:
            selection = "the information items"
        if "afterMnemonic" in assertion:
            selection += f" after <code>{escape(assertion['afterMnemonic'])}</code>"
        if "excludeMnemonics" in assertion:
            selection += ", excluding " + ", ".join(f"<code>{escape(m)}</code>" for m in assertion["excludeMnemonics"])
        sentence = f"{bound.capitalize()} of {selection} shall be present."
        extras = []
        if "encodings" in assertion:
            extras.append(("encodings", ", ".join(assertion["encodings"])))
        for key in ("errorCode", "failureMessage", "passCode", "passMessage"):
            if key in assertion:
                extras.append((key, assertion[key]))
        name = f"<strong>{escape(assertion['name'])}</strong>: " if "name" in assertion else ""
        description = f' {self.note(assertion["description"])}' if "description" in assertion else ""
        return f"<li>{name}{sentence}{self.annotations(extras)}{description}</li>"

    def element(self, node, anchor, level):
        identifier = ""
        if "id" in node or "startId" in node:
            identifier = f'<a class="identifier" href="#{anchor}">{escape(field_label(node))}</a> '
        mnemonic = f'<span class="mnemonic">{escape(node["mnemonic"])}</span> ' if "mnemonic" in node else ""
        name = f'<span class="name">{escape(node.get("name", ""))}</span>'
        parts = [f'<h{level} class="element-heading">{identifier}{mnemonic}{name}</h{level}>']
        if "description" in node:
            parts.append(f'<p class="description">{self.text(node["description"])}</p>')
        parts.append(self.property_table(self.property_rows(node)))
        for subfield in node.get("subfields", []):
            parts.append(self.subfield(subfield, anchor, min(level + 1, 6)))
        if "representations" in node:
            parts.append(self.representations(node["representations"]))
        return f'<article class="element" id="{anchor}">{"".join(parts)}</article>'

    def subfield(self, subfield, field_anchor, level):
        title = escape(subfield.get("name", "Subfield"))
        kind = escape(subfield["structure"]["kind"])
        parts = [f'<h{level}>{title} <span class="badge">{kind}</span></h{level}>']
        if "description" in subfield:
            parts.append(f'<p class="description">{self.text(subfield["description"])}</p>')
        parts.append(self.property_table(self.property_rows(subfield)))
        if "presenceAssertions" in subfield:
            items = "".join(self.presence_assertion(assertion) for assertion in subfield["presenceAssertions"])
            parts.append(f'<div class="assertions"><h{min(level + 1, 6)}>Presence assertions</h{min(level + 1, 6)}><ul>{items}</ul></div>')
        item_level = min(level + 1, 6)
        for entry in subfield["informationItems"]:
            if entry.get("type") == "informationItemSet":
                parts.append(self.item_set(entry, field_anchor, item_level))
            else:
                parts.append(self.item(entry, field_anchor, item_level))
        if "representations" in subfield:
            parts.append(self.representations(subfield["representations"]))
        return f'<section class="subfield">{"".join(parts)}</section>'

    def item(self, item, field_anchor, level):
        anchor = f"{field_anchor}-{slug(item['mnemonic'])}" if "mnemonic" in item else f"{field_anchor}-{slug(item['name'])}"
        return self.element(item, anchor, level)

    def item_set(self, item_set, field_anchor, level):
        identifier = f' id="{field_anchor}-set-{slug(item_set["id"])}"' if "id" in item_set else ""
        parts = [f'<h{level}>{escape(item_set["name"])} <span class="badge">information item set</span></h{level}>']
        parts.append(f'<p class="description">{self.text(item_set["description"])}</p>')
        parts.append(self.property_table(self.property_rows(item_set)))
        for item in item_set["informationItems"]:
            parts.append(self.item(item, field_anchor, min(level + 1, 6)))
        if "representations" in item_set:
            parts.append(self.representations(item_set["representations"]))
        return f'<section class="item-set"{identifier}>{"".join(parts)}</section>'

    def field(self, field):
        return self.element(field, f"field-{slug(field_key(field))}", 3)

    def feature_set(self, feature_set):
        parts = [f'<h3>{escape(feature_set["name"])} <span class="badge">feature set</span></h3>']
        if "description" in feature_set:
            parts.append(f'<p class="description">{self.text(feature_set["description"])}</p>')
        if "representations" in feature_set:
            parts.append(self.representations(feature_set["representations"]))
        parts.extend(self.field(field) for field in feature_set["fields"])
        return f'<section class="feature-set" id="feature-set-{slug(feature_set["name"])}">{"".join(parts)}</section>'

    def record(self, record):
        anchor = f"type-{slug(record['id'])}"
        parts = [f'<h2>Record Type-{escape(str(record["id"]))}: {escape(record["name"])}</h2>']
        parts.append(f'<p class="description">{self.text(record["description"])}</p>')
        if "representations" in record:
            parts.append(self.representations(record["representations"]))
        for entry in record["fields"]:
            if "fields" in entry and "mnemonic" not in entry:
                parts.append(self.feature_set(entry))
            else:
                parts.append(self.field(entry))
        return f'<section class="record" id="{anchor}">{"".join(parts)}</section>'

    def header(self, source):
        metadata = self.document["metadata"]
        version = f" - Version {escape(metadata['version'])}" if "version" in metadata else ""
        rows = [("Title", escape(metadata["title"]))]
        if "version" in metadata:
            rows.append(("Version", escape(metadata["version"])))
        if "date" in metadata:
            rows.append(("Date", escape(metadata["date"])))
        if "website" in metadata:
            url = escape(metadata["website"], quote=True)
            rows.append(("Website", f'<a href="{url}">{escape(metadata["website"])}</a>'))
        if self.encodings:
            entries = []
            for encoding in self.encodings.values():
                qualifiers = "; ".join(escape(encoding[key]) for key in ("family", "mediaType") if key in encoding)
                qualifier = f' <span class="note">({qualifiers})</span>' if qualifiers else ""
                entries.append(f"<li><code>{escape(encoding['id'])}</code> — <strong>{escape(encoding['name'])}</strong>{qualifier}</li>")
            rows.append(("Encodings", f'<ul class="plain">{"".join(entries)}</ul>'))
        description = f'<p class="description">{self.text(metadata["description"])}</p>' if "description" in metadata else ""
        records = len(self.document["recordTypes"])
        fields = sum(1 for record in self.document["recordTypes"] for _ in self.fields_of(record))
        raw = source.read_bytes()
        details = [
            ("File Name", f"<code>{escape(source.name)}</code>"),
            ("File Size", f"{len(raw):,} bytes"),
            ("SHA-256", f"<code>{hashlib.sha256(raw).hexdigest()}</code>"),
            ("Records Processed", str(records)),
            ("Fields Processed", str(fields)),
        ]
        detail_rows = "".join(f"<tr><th scope=\"row\">{name}</th><td>{value}</td></tr>" for name, value in details)
        generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        return (
            f'<header><h1>{escape(metadata["title"])}{version}</h1>{description}{self.property_table(rows)}'
            f'<table class="input-details"><caption>Input File Details</caption>{detail_rows}</table>'
            f'<p class="note">Generated on: {generated}</p></header>'
        )

    def patterns_section(self):
        if not self.patterns:
            return ""
        rows = "".join(
            f'<tr id="pattern-{slug(name)}"><th scope="row">{escape(name)}</th><td><code>{escape(pattern["regex"])}</code></td><td>{self.text(pattern.get("description", ""))}</td></tr>'
            for name, pattern in self.patterns.items()
        )
        return f'<section id="patterns"><h2>Pattern library</h2><table class="listing"><thead><tr><th>Name</th><th>Regular expression</th><th>Description</th></tr></thead><tbody>{rows}</tbody></table></section>'

    def tables_section(self):
        if not self.tables:
            return ""
        parts = ['<section id="tables"><h2>Tables</h2>']
        for table in self.tables.values():
            head = "".join(f"<th>{escape(column)}</th>" for column in table["columns"])
            body = "".join("<tr>" + "".join(f"<td>{escape(self.literal_text(cell))}</td>" for cell in row) + "</tr>" for row in table["rows"])
            description = f'<p class="description">{self.text(table["description"])}</p>' if "description" in table else ""
            parts.append(
                f'<section id="table-{slug(table["id"])}"><h3>Table {escape(table["id"])}: {escape(table["name"])}</h3>{description}'
                f'<table class="listing"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>'
            )
        parts.append("</section>")
        return "".join(parts)

    def catalog_section(self):
        if not self.catalog:
            return ""
        rows = []
        for function in self.catalog.values():
            args = ", ".join(
                f"{escape(arg['name'])}: {escape(arg['type'])}" + (f" [{escape(arg['cardinality'])}]" if "cardinality" in arg else "")
                for arg in function["args"]
            )
            if function.get("variadic"):
                args += ", …"
            returns = escape(function["returnType"])
            if function.get("returnCardinality", "one") != "one":
                returns += f" [{escape(function['returnCardinality'])}]"
            rows.append(
                f'<tr id="function-{slug(function["name"])}"><th scope="row"><code>{escape(function["name"])}</code></th>'
                f"<td><code>({args})</code></td><td><code>{returns}</code></td>"
                f'<td><code>{escape(function.get("onMissing", "error"))}</code></td><td>{self.text(function["description"])}</td></tr>'
            )
        return (
            '<section id="evaluator-catalog"><h2>Evaluator catalog</h2>'
            '<table class="listing"><thead><tr><th>Function</th><th>Arguments</th><th>Returns</th><th>On missing</th><th>Contract</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></section>'
        )

    def navigation(self):
        entries = [
            f'<li><a href="#type-{slug(record["id"])}">Record Type-{escape(str(record["id"]))}: {escape(record["name"])}</a></li>'
            for record in self.document["recordTypes"]
        ]
        extras = [
            (self.patterns, "patterns", "Pattern library"),
            (self.tables, "tables", "Tables"),
            (self.catalog, "evaluator-catalog", "Evaluator catalog"),
        ]
        entries.extend(f'<li><a href="#{anchor}">{label}</a></li>' for present, anchor, label in extras if present)
        return f'<nav><h2>Record types</h2><ul>{"".join(entries)}</ul></nav>'

    def render(self, source):
        title = escape(self.document["metadata"]["title"])
        body = "".join(self.record(record) for record in self.document["recordTypes"])
        return (
            f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{title}</title><style>{STYLE}</style></head>"
            f"<body>{self.navigation()}<main>{self.header(source)}{body}{self.patterns_section()}{self.tables_section()}{self.catalog_section()}</main></body></html>"
        )


STYLE = """
:root { --ink: #1f2933; --muted: #5f6b7a; --line: #d9dee5; --panel: #f6f8fa; --accent: #1d4ed8; --note: #0f766e; }
* { box-sizing: border-box; }
body { margin: 0; display: flex; font: 15px/1.55 system-ui, sans-serif; color: var(--ink); }
nav { position: sticky; top: 0; height: 100vh; overflow-y: auto; width: 18rem; flex: none; padding: 1.5rem 1rem; border-right: 1px solid var(--line); background: var(--panel); font-size: 13px; }
nav h2 { font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
nav ul { list-style: none; padding: 0; }
nav li { margin: .4rem 0; }
main { flex: 1; min-width: 0; padding: 2rem 3rem; max-width: 72rem; }
a { color: var(--accent); }
code { font: 12.5px/1.4 ui-monospace, monospace; background: #fff; border: 1px solid var(--line); border-radius: 3px; padding: 0 .3em; color: #b4235a; }
table { border-collapse: collapse; width: 100%; margin: .75rem 0; }
th, td { text-align: left; vertical-align: top; padding: .45rem .75rem; border-top: 1px solid var(--line); }
:is(.properties, .syntax, .representations, .input-details) th[scope=row] { width: 11rem; font-size: 11px; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); text-align: right; }
caption { text-align: left; font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--accent); padding: .4rem 0; }
.element { border: 1px solid var(--line); border-radius: 6px; margin: 1.25rem 0; padding: 0 1.25rem 1rem; }
.element .element { margin-left: .5rem; }
.element-heading { display: flex; gap: .6rem; align-items: baseline; margin: 0 -1.25rem; padding: .8rem 1.25rem; background: var(--panel); border-bottom: 1px solid var(--line); font-size: 16px; }
.identifier { text-decoration: underline dashed; }
.mnemonic { font: 700 11px ui-monospace, monospace; border: 1px solid var(--line); background: #fff; border-radius: 3px; padding: .1em .45em; }
.badge { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; padding: .15em .5em; border-radius: 3px; background: #e5e7eb; color: var(--muted); }
.badge-mandatory { background: #fde2e2; color: #9b1c1c; }
.badge-optional { background: #def7ec; color: #046c4e; }
.badge-user-defined { background: #e1effe; color: #1e429f; }
.note { color: var(--note); font-style: italic; }
.semantics { color: var(--muted); font-size: 12px; }
.conditional { border-left: 3px solid var(--accent); background: var(--panel); padding: .6rem 1rem; border-radius: 4px; }
.conditional > p.note { margin-top: 0; }
.case { font: 13px/1.6 ui-monospace, monospace; margin: .35rem 0; }
.case-result { margin: .25rem 0 .6rem 1.5rem; border: 1px dashed var(--line); background: #fff; padding: .5rem .75rem; border-radius: 4px; }
.keyword { color: #7c3aed; font-weight: 700; }
.ref a, .ref { font-weight: 600; }
.path { margin: .3rem 0; }
.subfield, .item-set, .feature-set { border-left: 2px solid var(--line); padding-left: 1rem; margin: 1rem 0; }
ul.plain { list-style: none; padding: 0; margin: 0; }
figure { margin: .5rem 0; }
figure img { max-width: 100%; }
header table.properties, .input-details { border: 1px solid var(--line); }
"""


def main(argv=None):
    parser = argparse.ArgumentParser(description="Transform a validated MRS document into HTML.")
    parser.add_argument("document", help="combined, validated MRS JSON file")
    parser.add_argument("-o", "--output", required=True, help="HTML file to write")
    args = parser.parse_args(argv)
    source = Path(args.document)
    with open(source, encoding="utf-8") as handle:
        document = json.load(handle)
    html = Renderer(document).render(source)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(html, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
