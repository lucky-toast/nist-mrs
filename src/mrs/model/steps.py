from mrs.model.grammar import find_word, is_formal, parse_condition, parse_expression, say, starts_with
from mrs.model.tokens import Token, join_surface

TERMINAL_WORDS = {
    ("continue",): "continue",
    ("break",): "break",
    ("abort", "these", "steps"): "abort",
}


def prose(tokens: list[Token]) -> dict:
    references = [{"text": token.text, "href": token.href} for token in tokens if token.kind in ("term", "dfn") and token.href]
    node = {"kind": "prose", "text": join_surface([token.text for token in tokens])}
    if references:
        node["references"] = references
    return node


def condition_or_prose(tokens: list[Token]) -> dict:
    return parse_condition(tokens) or prose(tokens)


def expression_or_prose(tokens: list[Token]) -> dict:
    return parse_expression(tokens) or prose(tokens)


def strip_period(tokens: list[Token]) -> list[Token]:
    while tokens and tokens[-1].kind == "word" and tokens[-1].text in (".", ":"):
        tokens = tokens[:-1]
    return tokens


def capitalized(tokens: list[Token]) -> list[Token]:
    if tokens and tokens[0].kind == "word":
        return [Token("word", tokens[0].text[:1].upper() + tokens[0].text[1:]), *tokens[1:]]
    return tokens


def parse_step(tokens: list[Token]) -> dict:
    opens_block = bool(tokens) and tokens[-1].text == ":"
    tokens = strip_period(tokens)
    step = _parse(tokens)
    if opens_block:
        step["opensBlock"] = True
    return step


def _parse(tokens: list[Token]) -> dict:
    step = _simple(tokens)
    if step_is_formal(step):
        return step
    return _compound(tokens) or step


def _compound(tokens: list[Token]) -> dict | None:
    for index, token in enumerate(tokens):
        if token.kind != "word" or token.text not in (",", "and") or index == 0:
            continue
        joiner, tail = (f" {token.text}" if token.text == "and" else token.text), tokens[index + 1 :]
        if token.text == "," and tail and tail[0].kind == "word" and tail[0].text in ("and", "then"):
            joiner, tail = f", {tail[0].text}", tail[1:]
        first = _simple(tokens[:index])
        if not tail or not step_is_formal(first):
            continue
        second = _continuation(first, tail)
        if second is None:
            continue
        rest = second["parts"] if second["kind"] == "compound" else [second]
        joiners = second["joiners"] if second["kind"] == "compound" else []
        return {"kind": "compound", "parts": [first, *rest], "joiners": [joiner, *joiners]}
    return None


def _continuation(first: dict, tail: list[Token]) -> dict | None:
    if first["kind"] == "set" and not starts_with(tail, "set"):
        elided = _parse([Token("word", "Set"), *tail])
        if elided["kind"] == "set" and step_is_formal(elided):
            return {**elided, "verbElided": True}
    second = _parse(capitalized(tail))
    return second if step_is_formal(second) else None


def _simple(tokens: list[Token]) -> dict:
    lowered = tuple(token.text.lower() for token in tokens)
    if lowered in TERMINAL_WORDS:
        return {"kind": TERMINAL_WORDS[lowered]}
    if starts_with(tokens, "Let") and len(tokens) > 3 and tokens[1].kind == "var" and tokens[2].text == "be":
        return {"kind": "let", "variable": tokens[1].text, "value": expression_or_prose(tokens[3:])}
    if starts_with(tokens, "Set"):
        index = find_word(tokens, "to")
        while index > 1:
            target = parse_expression(tokens[1:index])
            if target:
                return {"kind": "set", "target": target, "value": expression_or_prose(tokens[index + 1 :])}
            index = find_word(tokens, "to", index + 1)
    if starts_with(tokens, "Return"):
        return {"kind": "return", "value": expression_or_prose(tokens[1:])} if len(tokens) > 1 else {"kind": "return"}
    if starts_with(tokens, "Assert", ":"):
        return {"kind": "assert", "condition": condition_or_prose(tokens[2:])}
    if starts_with(tokens, "If"):
        return _conditional("if", tokens[1:])
    if starts_with(tokens, "Otherwise", ","):
        consequent = tokens[2:]
        return {"kind": "otherwise", "then": parse_step(capitalized(consequent))} if consequent else {"kind": "otherwise"}
    if starts_with(tokens, "Otherwise"):
        return {"kind": "otherwise"}
    if starts_with(tokens, "For", "each") and len(tokens) > 4 and tokens[2].kind == "var" and tokens[3].text in ("of", "in"):
        return {"kind": "forEach", "variable": tokens[2].text, "preposition": tokens[3].text, "collection": expression_or_prose(tokens[4:])}
    if starts_with(tokens, "For", "each") and len(tokens) > 5 and tokens[3].kind == "var" and tokens[4].text in ("of", "in"):
        return {"kind": "forEach", "itemType": tokens[2].text, "variable": tokens[3].text, "preposition": tokens[4].text, "collection": expression_or_prose(tokens[5:])}
    if starts_with(tokens, "While"):
        return {"kind": "while", "condition": condition_or_prose(tokens[1:])}
    if starts_with(tokens, "Append") and (split := _split_expressions(tokens[1:], "to")):
        return {"kind": "append", "item": split[0], "list": split[1]}
    if (starts_with(tokens, "Increase") or starts_with(tokens, "Decrease")) and (split := _split_expressions(tokens[1:], "by")):
        return {"kind": tokens[0].text.lower(), "target": split[0], "amount": split[1]}
    if starts_with(tokens, "Jump", "to", "the") and len(tokens) == 5 and tokens[4].text == "step":
        return {"kind": "goto", "target": tokens[3].text}
    if starts_with(tokens, "Throw") and len(tokens) == 3 and tokens[1].text in ("a", "an") and tokens[2].kind == "term":
        return {"kind": "throw", "article": tokens[1].text, "error": {"kind": "term", "text": tokens[2].text, "href": tokens[2].href}}
    if len(tokens) == 2 and tokens[0].kind == "term" and tokens[1].kind == "term" and tokens[1].text == "validation error":
        return {"kind": "validationError", "error": {"kind": "term", "text": tokens[0].text, "href": tokens[0].href}}
    if len(tokens) >= 3 and tokens[-2].text == "validation" and tokens[-1].text == "error" and len(tokens) == 3 and tokens[0].kind == "term":
        return {"kind": "validationError", "error": {"kind": "term", "text": tokens[0].text, "href": tokens[0].href}}
    return {"kind": "other", "text": prose(tokens)}


def _split_expressions(tokens: list[Token], word: str) -> tuple[dict, dict] | None:
    index = find_word(tokens, word)
    while index > 0:
        left, right = parse_expression(tokens[:index]), parse_expression(tokens[index + 1 :])
        if left and right:
            return left, right
        index = find_word(tokens, word, index + 1)
    return None


def _conditional(kind: str, tokens: list[Token]) -> dict:
    candidates = []
    for index, token in enumerate(tokens):
        if token.kind != "word" or token.text != ",":
            continue
        condition = parse_condition(tokens[:index])
        if condition is None:
            continue
        rest = tokens[index + 1 :]
        step = {"kind": kind, "condition": condition}
        if starts_with(rest, "then"):
            step["thenKeyword"] = True
            rest = rest[1:]
        if rest:
            step["then"] = parse_step(capitalized(rest))
        if step_is_formal(step):
            return step
        candidates.append(step)
    if candidates:
        return candidates[0]
    then = _find_then(tokens)
    if then is not None:
        step = {"kind": kind, "condition": prose(tokens[:then]), "thenKeyword": True}
        rest = tokens[then + 2 :]
        if rest:
            step["then"] = parse_step(capitalized(rest))
        return step
    return {"kind": kind, "condition": condition_or_prose(tokens)}


def _find_then(tokens: list[Token]) -> int | None:
    for index in range(len(tokens) - 1):
        if tokens[index].text == "," and tokens[index + 1].text == "then":
            return index
    return None


def say_step(step: dict) -> str:
    text = _say_step(step)
    return f"{text}:" if step.get("opensBlock") else text


def _say_step(step: dict) -> str:
    kind = step["kind"]
    if kind in ("continue", "break"):
        return kind.capitalize()
    if kind == "abort":
        return "Abort these steps"
    if kind == "let":
        return join_surface(["Let", step["variable"], "be", say(step["value"])])
    if kind == "set":
        return join_surface(["Set", say(step["target"]), "to", say(step["value"])])
    if kind == "return":
        return join_surface(["Return", say(step["value"])]) if "value" in step else "Return"
    if kind == "assert":
        return join_surface(["Assert:", say(step["condition"])])
    if kind == "if":
        parts = ["If", say(step["condition"])]
        if "then" in step or step.get("thenKeyword"):
            parts.append(",")
        if step.get("thenKeyword"):
            parts.append("then")
        if "then" in step:
            parts.append(_lowercase_first(say_step(step["then"])))
        return join_surface(parts)
    if kind == "otherwise":
        return join_surface(["Otherwise", ",", _lowercase_first(say_step(step["then"]))]) if "then" in step else "Otherwise"
    if kind == "forEach":
        return join_surface(["For each", step.get("itemType", ""), step["variable"], step["preposition"], say(step["collection"])])
    if kind == "while":
        return join_surface(["While", say(step["condition"])])
    if kind == "compound":
        text = _say_step(step["parts"][0])
        for joiner, part in zip(step["joiners"], step["parts"][1:]):
            spoken = _lowercase_first(_say_step(part))
            if part.get("verbElided"):
                spoken = spoken.removeprefix("set ")
            text = f"{text}{joiner} {spoken}"
        return text
    if kind == "append":
        return join_surface(["Append", say(step["item"]), "to", say(step["list"])])
    if kind in ("increase", "decrease"):
        return join_surface([kind.capitalize(), say(step["target"]), "by", say(step["amount"])])
    if kind == "goto":
        return f"Jump to the {step['target']} step"
    if kind == "throw":
        return join_surface(["Throw", step["article"], step["error"]["text"]])
    if kind == "validationError":
        return join_surface([step["error"]["text"], "validation error"])
    return say(step["text"])


def _lowercase_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text[:1].isupper() and not text[1:2].isupper() else text


def step_is_formal(step: dict) -> bool:
    structure = {key: value for key, value in step.items() if key not in ("steps", "id", "source", "notes")}
    return structure.get("kind") != "other" and is_formal(structure)
