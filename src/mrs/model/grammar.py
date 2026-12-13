import re

from mrs.model.tokens import Token, join_surface

LITERAL_WORDS = {"null": None, "failure": "failure", "true": True, "false": False}
CODE_POINT = re.compile(r"^U\+[0-9A-F]{4,6}$")
NUMBER = re.compile(r"^\d+$")
HEX = re.compile(r"^0x[0-9A-F]+$")
STRING = re.compile(r'^"[^"]*"$')
CALL_LINKS = ("on", "given", "with")


def words(tokens: list[Token]) -> list[str]:
    return [token.text if token.kind == "word" else f"\0{token.kind}" for token in tokens]


def starts_with(tokens: list[Token], *phrase: str) -> bool:
    return len(tokens) >= len(phrase) and all(
        token.kind == "word" and token.text == word for token, word in zip(tokens, phrase)
    )


def find_word(tokens: list[Token], word: str, start: int = 0) -> int:
    for index in range(start, len(tokens)):
        if tokens[index].kind == "word" and tokens[index].text == word:
            return index
    return -1


def split_on(tokens: list[Token], word: str) -> list[list[Token]]:
    parts, current = [], []
    for token in tokens:
        if token.kind == "word" and token.text == word:
            parts.append(current)
            current = []
        else:
            current.append(token)
    parts.append(current)
    return parts


def ref(token: Token) -> dict:
    return {"kind": "ref", "scope": "context", "name": token.text}


def term(token: Token) -> dict:
    node = {"kind": "term", "text": token.text}
    if token.href:
        node["href"] = token.href
    return node


def literal(value, text: str, value_type: str) -> dict:
    return {"kind": "literal", "value": value, "valueType": value_type, "text": text}


def parse_expression(tokens: list[Token]) -> dict | None:
    if not tokens:
        return None
    if len(tokens) == 1:
        return _single(tokens[0])
    if starts_with(tokens, "the", "empty", "string") and len(tokens) == 3:
        return literal("", "the empty string", "string")
    if tokens[0].kind == "word" and _annotated(tokens):
        value_type = "codePoint" if CODE_POINT.match(tokens[0].text) else "byte"
        return literal(tokens[0].text, join_surface([token.text for token in tokens]), value_type)
    if starts_with(tokens, "an", "empty", "list") and len(tokens) == 3:
        return literal([], "an empty list", "list")
    if starts_with(tokens, "the", "result", "of"):
        return _call(tokens[3:])
    if starts_with(tokens, "a", "new") and len(tokens) == 3 and tokens[2].kind == "term":
        return {"kind": "construct", "type": term(tokens[2])}
    if starts_with(tokens, "the") and len(tokens) >= 4 and tokens[1].kind == "term" and tokens[2].text == "of":
        argument = parse_expression(tokens[3:])
        if argument:
            return {"kind": "call", "form": "the-of", "function": term(tokens[1]), "args": [argument]}
    possessive = _last_possessive(tokens)
    if possessive is not None:
        owner = parse_expression(tokens[:possessive])
        member = tokens[possessive + 1 :]
        if owner and len(member) == 1 and member[0].kind == "term":
            return {"kind": "member", "object": owner, "member": term(member[0])}
    return None


def _annotated(tokens: list[Token]) -> bool:
    head = tokens[0].text
    if not (CODE_POINT.match(head) or HEX.match(head)):
        return False
    rest = tokens[1:]
    return len(rest) >= 3 and rest[0].text == "(" and rest[-1].text == ")" and all(token.text != ")" for token in rest[1:-1])


def _single(token: Token) -> dict | None:
    if token.kind == "var":
        return ref(token)
    if token.kind in ("term", "dfn"):
        return term(token)
    if token.kind == "code":
        return literal(token.text, token.text, "code")
    if token.text in LITERAL_WORDS:
        value_type = "boolean" if token.text in ("true", "false") else token.text
        return literal(LITERAL_WORDS[token.text], token.text, value_type)
    if token.kind == "word" and STRING.match(token.text):
        return literal(token.text[1:-1], token.text, "string")
    if token.kind == "word" and (CODE_POINT.match(token.text) or HEX.match(token.text)):
        return literal(token.text, token.text, "codePoint" if CODE_POINT.match(token.text) else "byte")
    if NUMBER.match(token.text):
        return literal(int(token.text), token.text, "integer")
    return None


def _last_possessive(tokens: list[Token]) -> int | None:
    for index in range(len(tokens) - 1, 0, -1):
        if tokens[index].kind == "word" and tokens[index].text == "’s":
            return index
    return None


def _call(tokens: list[Token]) -> dict | None:
    if starts_with(tokens, "running", "the") and len(tokens) >= 3 and tokens[2].kind == "term":
        call = _call([tokens[0], *tokens[2:]])
        return {**call, "article": "the"} if call else None
    if starts_with(tokens, "running") and len(tokens) >= 2 and tokens[1].kind == "term":
        function, rest = tokens[1], tokens[2:]
        if not rest:
            return {"kind": "call", "form": "running", "function": term(function), "args": []}
        if rest[0].kind == "word" and rest[0].text in CALL_LINKS:
            args = _arguments(rest[1:])
            if args is not None:
                return {"kind": "call", "form": f"running-{rest[0].text}", "function": term(function), "args": args}
        return None
    if tokens and tokens[0].kind == "term":
        args = _arguments(tokens[1:]) if len(tokens) > 1 else []
        if args is not None:
            return {"kind": "call", "form": "result-of", "function": term(tokens[0]), "args": args}
    return None


def _arguments(tokens: list[Token]) -> list[dict] | None:
    groups = [group for part in split_on(tokens, "and") for group in split_on(part, ",")]
    groups = [group for group in groups if group]
    parsed = [parse_expression(group) for group in groups]
    return None if any(argument is None for argument in parsed) else parsed


def parse_condition(tokens: list[Token]) -> dict | None:
    comparison = _comparison(tokens)
    if comparison:
        return comparison
    for word, operator in (("or", "or"), ("and", "and")):
        parts = [_strip_comma(part) for part in split_on(tokens, word)]
        if len(parts) > 1 and all(parts):
            parsed = [_comparison(part) or parse_condition(part) for part in parts]
            if all(parsed):
                return {"kind": "logical", "op": operator, "args": parsed, "returnType": "boolean"}
    return None


def _strip_comma(tokens: list[Token]) -> list[Token]:
    return tokens[:-1] if tokens and tokens[-1].text == "," else tokens


PHRASE_OPERATORS = (
    (("starts", "with"), "startsWith"),
    (("ends", "with"), "endsWith"),
    (("does", "not", "start", "with"), "notStartsWith"),
    (("does", "not", "end", "with"), "notEndsWith"),
    (("does", "not", "contain"), "notContains"),
    (("contains",), "contains"),
)


PREDICATE_VERBS = ("is", "has", "includes", "does")


def _predicate(tokens: list[Token]) -> dict | None:
    if len(tokens) < 2:
        return None
    phrase = tokens[-1]
    if phrase.kind == "term" and phrase.text.split()[0] in PREDICATE_VERBS:
        subject = parse_expression(tokens[:-1])
        return {"kind": "predicate", "subject": subject, "phrase": term(phrase), "returnType": "boolean"} if subject else None
    for wording in (("is", "given"), ("is", "not", "given")):
        if len(tokens) > len(wording) and all(token.text == word for token, word in zip(tokens[-len(wording) :], wording)):
            subject = parse_expression(tokens[: -len(wording)])
            if subject:
                return {"kind": "predicate", "subject": subject, "phrase": {"kind": "term", "text": " ".join(wording)}, "returnType": "boolean"}
    return None


def _comparison(tokens: list[Token]) -> dict | None:
    predicate = _predicate(tokens)
    if predicate:
        return predicate
    for phrase, operator in PHRASE_OPERATORS:
        for index in range(1, len(tokens)):
            if starts_with(tokens[index:], *phrase):
                left = parse_expression(tokens[:index])
                right = parse_expression(tokens[index + len(phrase) :])
                if left and right:
                    return _compare(operator, left, right)
    index = find_word(tokens, "is")
    if index < 1:
        return None
    left = parse_expression(tokens[:index])
    rest = tokens[index + 1 :]
    negated = starts_with(rest, "not")
    if negated:
        rest = rest[1:]
    if not left or not rest:
        return None
    if rest[0].text in ("a", "an") and len(rest) == 2 and rest[1].kind == "term":
        return _compare("notIsA" if negated else "isA", left, term(rest[1]), article=rest[0].text)
    alternatives = [_strip_comma(part) for part in split_on(rest, "or")]
    values = [parse_expression(part) for part in alternatives]
    if any(value is None for value in values):
        return None
    if len(values) == 1:
        return _compare("ne" if negated else "eq", left, values[0])
    return _compare("notIn" if negated else "in", left, {"kind": "list", "items": values})


def _compare(operator: str, left: dict, right: dict, **extra) -> dict:
    return {"kind": "comparison", "op": operator, "left": left, "right": right, "returnType": "boolean", **extra}


def series(parts: list[str], conjunction: str) -> list[str]:
    if len(parts) == 1:
        return parts
    if len(parts) == 2:
        return [parts[0], conjunction, parts[1]]
    joined = []
    for index, part in enumerate(parts):
        if index == len(parts) - 1:
            joined.append(conjunction)
        joined.append(part)
        if index < len(parts) - 1:
            joined.append(",")
    return joined


def say(node: dict) -> str:
    kind = node["kind"]
    if kind == "ref":
        return node["name"]
    if kind == "term":
        return node["text"]
    if kind == "literal":
        if "text" in node:
            return node["text"]
        value = node["value"]
        return join_surface(series([str(item) for item in value], "or")) if isinstance(value, list) else str(value)
    if kind == "construct":
        return f"a new {node['type']['text']}"
    if kind == "member":
        return join_surface([say(node["object"]), "’s", node["member"]["text"]])
    if kind == "call":
        return _say_call(node)
    if kind == "list":
        return join_surface(series([say(item) for item in node["items"]], "or"))
    if kind == "comparison":
        return _say_comparison(node)
    if kind == "predicate":
        return join_surface([say(node["subject"]), node["phrase"]["text"]])
    if kind == "logical":
        return join_surface(series([say(arg) for arg in node["args"]], node["op"]))
    if kind == "prose":
        return node["text"]
    raise ValueError(f"Cannot say {kind!r}")


def _say_call(node: dict) -> str:
    function = node["function"]["text"]
    args = join_surface(series([say(arg) for arg in node["args"]], "and")) if node["args"] else ""
    form = node["form"]
    if form == "the-of":
        return f"the {function} of {args}"
    if form == "result-of":
        return join_surface(["the result of", function, args])
    link = form.removeprefix("running").removeprefix("-")
    return join_surface(["the result of running", node.get("article", ""), function, link, args])


COMPARISON_WORDS = {
    "eq": "is",
    "ne": "is not",
    "in": "is",
    "notIn": "is not",
    "startsWith": "starts with",
    "endsWith": "ends with",
    "notStartsWith": "does not start with",
    "notEndsWith": "does not end with",
    "contains": "contains",
    "notContains": "does not contain",
}


def _say_comparison(node: dict) -> str:
    operator = node["op"]
    if operator in ("isA", "notIsA"):
        verb = "is not" if operator == "notIsA" else "is"
        return join_surface([say(node["left"]), verb, node.get("article", "a"), say(node["right"])])
    return join_surface([say(node["left"]), COMPARISON_WORDS[operator], say(node["right"])])


def is_formal(node) -> bool:
    if isinstance(node, dict):
        if node.get("kind") == "prose":
            return False
        return all(is_formal(value) for value in node.values())
    if isinstance(node, list):
        return all(is_formal(item) for item in node)
    return True
