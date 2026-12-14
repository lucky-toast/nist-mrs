import argparse
import json
import re
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

DEFAULT_SCHEMA = Path(__file__).resolve().parent.parent / "schema" / "mrs.schema.json"
NUMERIC = {"integer", "decimal", "number"}


def label(node, index):
    if isinstance(node, dict):
        if "fields" in node and isinstance(node.get("id"), int):
            return f"Type-{node['id']} {node.get('name', '')}".strip()
        if "id" in node or "startId" in node:
            identifier = node.get("id") or "-".join(str(node[key]) for key in ("startId", "endId") if key in node)
            return f"{identifier} {node.get('mnemonic', '')}".strip()
        for key in ("mnemonic", "name"):
            if isinstance(node.get(key), str):
                return node[key]
    return f"#{index}"


def friendly_path(document, path):
    parts = []
    node = document
    for segment in path:
        if isinstance(segment, int):
            siblings = [label(sibling, index) for index, sibling in enumerate(node)]
            text = siblings[segment]
            if siblings.count(text) > 1:
                text = f"{text} #{segment}"
            node = node[segment]
            parts.append(f"[{text}]")
        else:
            node = node[segment]
            parts.append(f".{segment}" if parts else segment)
    return "".join(parts) or "(document root)"


def walk(node, path=()):
    yield node, path
    if isinstance(node, dict):
        for key, value in node.items():
            yield from walk(value, path + (key,))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from walk(value, path + (index,))


def static_type(expression):
    kind = expression.get("kind")
    if kind == "literal":
        if "valueType" in expression:
            return expression["valueType"]
        value = expression.get("value")
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, int):
            return "integer"
        if isinstance(value, float):
            return "decimal"
        if isinstance(value, str):
            return "string"
        return None
    if kind == "ref":
        return expression.get("expectedType")
    if kind in ("call", "math"):
        return expression.get("returnType")
    if kind in ("comparison", "logical"):
        return "boolean"
    return None


def static_cardinality(expression):
    kind = expression.get("kind")
    if kind == "literal":
        return expression.get("cardinality", "one")
    if kind == "ref":
        return expression.get("cardinality")
    if kind == "call":
        return expression.get("returnCardinality", "one")
    return "one"


def type_agrees(declared, actual):
    return declared == actual or (declared == "number" and actual in NUMERIC)


def call_problems(call, function):
    problems = []
    args = call.get("args", [])
    params = function["args"]
    if function.get("variadic"):
        if len(args) < len(params):
            problems.append(f"takes at least {len(params)} argument(s), got {len(args)}")
    elif len(args) != len(params):
        problems.append(f"takes {len(params)} argument(s), got {len(args)}")
    for position, argument in enumerate(args):
        if not params:
            break
        param = params[min(position, len(params) - 1)]
        actual = static_type(argument)
        if actual is None:
            problems.append(f"argument {position + 1} ({param['name']}) has no declared type; expected {param['type']}")
        elif not type_agrees(param["type"], actual):
            problems.append(f"argument {position + 1} ({param['name']}) is {actual}; expected {param['type']}")
        if "cardinality" in param:
            cardinality = static_cardinality(argument)
            if cardinality is not None and cardinality != param["cardinality"]:
                problems.append(f"argument {position + 1} ({param['name']}) has cardinality {cardinality}; expected {param['cardinality']}")
    if call.get("returnType") != function["returnType"]:
        problems.append(f"returnType is {call.get('returnType')}; catalog says {function['returnType']}")
    if call.get("returnCardinality", "one") != function.get("returnCardinality", "one"):
        problems.append(f"returnCardinality is {call.get('returnCardinality', 'one')}; catalog says {function.get('returnCardinality', 'one')}")
    if call.get("onMissing", "error") != function.get("onMissing", "error"):
        problems.append(f"onMissing is {call.get('onMissing', 'error')}; catalog says {function.get('onMissing', 'error')}")
    return problems


def duplicate_problems(document, collection, key, noun):
    problems = []
    seen = {}
    for index, entry in enumerate(document.get(collection, [])):
        path = (collection, index)
        if entry[key] in seen:
            problems.append((path, f"{noun} {entry[key]} is already defined at {friendly_path(document, seen[entry[key]])}"))
        else:
            seen[entry[key]] = path
    return problems


def fields_with_paths(document):
    for record_index, record in enumerate(document["recordTypes"]):
        for entry_index, entry in enumerate(record.get("fields", [])):
            base = ("recordTypes", record_index, "fields", entry_index)
            if "fields" in entry:
                for field_index, field in enumerate(entry["fields"]):
                    yield field, base + ("fields", field_index)
            else:
                yield entry, base


def id_key(identifier):
    if re.fullmatch(r"\d+(\.\d+)*", identifier):
        return tuple(int(part) for part in identifier.split("."))
    return None


def id_label(field):
    return field["id"] if "id" in field else f"{field['startId']}-{field['endId']}"


def field_id_problems(document):
    problems = []
    exact = {}
    spans = []
    for field, path in fields_with_paths(document):
        first, last = (field["id"], field["id"]) if "id" in field else (field["startId"], field["endId"])
        start, end = id_key(first), id_key(last)
        if start is not None and end is not None:
            if start > end:
                problems.append((path, f"field range {id_label(field)} ends before it starts"))
                continue
            spans.append((start, end, field, path))
            continue
        if (first, last) in exact:
            problems.append((path, f"field {id_label(field)} is already defined at {exact[(first, last)]}"))
        else:
            exact[(first, last)] = friendly_path(document, path)

    spans.sort(key=lambda span: (span[0], span[1]))
    widest = None
    for start, end, field, path in spans:
        if widest is not None and start <= widest[1]:
            owner = widest[2]
            verb = "is already defined" if id_label(owner) == id_label(field) else f"overlaps field {id_label(owner)}"
            problems.append((path, f"field {id_label(field)} {verb} at {friendly_path(document, widest[3])}"))
        if widest is None or end > widest[1]:
            widest = (start, end, field, path)
    return problems


def reference_problems(document):
    problems = []
    catalog = {function["name"]: function for function in document.get("evaluatorCatalog", [])}
    encodings = {encoding["id"] for encoding in document.get("encodings", [])}
    patterns = document.get("patterns", {})
    tables = {table["id"]: table for table in document.get("tables", [])}

    problems.extend(duplicate_problems(document, "evaluatorCatalog", "name", "function"))
    problems.extend(duplicate_problems(document, "encodings", "id", "encoding"))
    problems.extend(duplicate_problems(document, "tables", "id", "table"))
    problems.extend(duplicate_problems(document, "recordTypes", "id", "record type"))
    problems.extend(field_id_problems(document))

    for name, pattern in patterns.items():
        try:
            re.compile(pattern["regex"])
        except re.error as error:
            problems.append((("patterns", name), f"regex does not compile: {error}"))

    for table in document.get("tables", []):
        width = len(table["columns"])
        for row_index, row in enumerate(table["rows"]):
            if len(row) != width:
                problems.append((("tables",), f"table {table['id']} row {row_index} has {len(row)} cells; expected {width}"))

    for node, path in walk(document):
        if not isinstance(node, dict):
            continue
        if node.get("kind") == "call" and path[:1] != ("evaluatorCatalog",):
            function = catalog.get(node.get("name"))
            if function is None:
                problems.append((path, f"function {node.get('name')} is not in evaluatorCatalog"))
            else:
                problems.extend((path, f"{node['name']}: {problem}") for problem in call_problems(node, function))
        if path and path[-1] == "representations":
            problems.extend((path, f"encoding {key} is not declared in encodings") for key in node if key not in encodings)
        if node.get("kind") == "ref":
            if "encodingId" in node and node["encodingId"] not in encodings:
                problems.append((path, f"encoding {node['encodingId']} is not declared in encodings"))
            if node.get("value") in ("encoded", "wire") and "encodingId" not in node:
                problems.append((path, f"a {node['value']} value reference needs encodingId"))
        if "patternRef" in node and node["patternRef"] not in patterns:
            problems.append((path, f"pattern {node['patternRef']} is not in the pattern library"))
        if isinstance(node.get("tableRef"), dict):
            reference = node["tableRef"]
            table = tables.get(reference.get("table"))
            if table is None:
                problems.append((path, f"table {reference.get('table')} is not defined"))
            elif "column" in reference and reference["column"] not in table["columns"]:
                problems.append((path, f"table {table['id']} has no column {reference['column']}"))
    return problems


def misses_discriminator(errors, base):
    return any(
        error.validator == "const" and list(error.absolute_path) == base + ["kind"]
        for error in errors
    )


def leaves(errors):
    for error in errors:
        if not error.context:
            yield error
            continue
        base = list(error.absolute_path)
        branches = {}
        for child in error.context:
            branches.setdefault(child.relative_schema_path[0], []).append(child)
        kept = [branch for branch in branches.values() if not misses_discriminator(leaves(branch), base)]
        for branch in kept or branches.values():
            yield from leaves(branch)


def most_relevant(errors):
    candidates = list(leaves(errors))
    deepest = max(len(error.absolute_path) for error in candidates)
    return best_match(error for error in candidates if len(error.absolute_path) == deepest)


def short_message(error):
    if error.validator == "not" and isinstance(error.validator_value, dict) and "required" in error.validator_value:
        names = error.validator_value["required"]
        return f"must not have {names[0]}" if len(names) == 1 else f"must not have both {' and '.join(names)}"
    message = error.message
    return message if len(message) <= 240 else f"{error.validator} constraint failed: {json.dumps(error.validator_value)[:200]}"


def validate(document, schema):
    validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
    errors = list(validator.iter_errors(document))
    if errors:
        error = most_relevant(errors)
        return [(tuple(error.absolute_path), short_message(error))], len(errors)
    return reference_problems(document), 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate a combined MRS document.")
    parser.add_argument("document", help="combined MRS JSON file")
    parser.add_argument("-s", "--schema", default=str(DEFAULT_SCHEMA))
    args = parser.parse_args(argv)

    try:
        with open(args.document, encoding="utf-8") as handle:
            document = json.load(handle)
    except json.JSONDecodeError as error:
        print(f"Syntax error in {args.document} at line {error.lineno}, column {error.colno}: {error.msg}")
        return 1
    with open(args.schema, encoding="utf-8") as handle:
        schema = json.load(handle)

    problems, schema_error_count = validate(document, schema)
    if schema_error_count:
        path, message = problems[0]
        print(f"Schema validation failed ({schema_error_count} top-level error(s)). Most relevant:")
        print(f"  At: {friendly_path(document, path)}")
        print(f"  Error: {message}")
        return 1
    if problems:
        print(f"Reference validation failed ({len(problems)} problem(s)):")
        for path, message in problems:
            print(f"  At: {friendly_path(document, path)}")
            print(f"  Error: {message}")
        return 1
    print(f"Valid: {args.document} conforms to {Path(args.schema).name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
