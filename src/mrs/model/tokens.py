import re
from dataclasses import dataclass

WORD = re.compile(r"\"[^\"\s]*\"|[A-Za-z0-9_+\-]+(?:’s)?|’s|\S")
NO_SPACE_BEFORE = frozenset({",", ".", ":", ";", ")", "’s", "]"})
NO_SPACE_AFTER = frozenset({"(", "["})


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    href: str | None = None

    def surface(self) -> str:
        return self.text


def tokenize(nodes: list) -> list[Token]:
    tokens: list[Token] = []
    for node in nodes:
        tokens.extend(_tokens(node))
    return tokens


def _tokens(node) -> list[Token]:
    if isinstance(node, str):
        return [Token("word", word) for word in _words(node)]
    kind = node.get("kind")
    content = node.get("content", [])
    if kind == "var":
        return [Token("var", plain(content))]
    if kind in ("xref", "link", "sectionRef", "biblioRef") or (kind == "code" and _single_link(content)):
        target = node if kind != "code" else _single_link(content)
        text = plain(target.get("content", [])) if target.get("content") else target.get("key", "")
        return [Token("term", " ".join(text.split()), target.get("href"))]
    if kind == "code":
        return [Token("code", plain(content))]
    if kind == "dfn":
        return [Token("dfn", " ".join(plain(content).split()), f"#{node['id']}")]
    return tokenize(content)


def _single_link(content: list):
    links = [node for node in content if isinstance(node, dict) and node.get("kind") in ("xref", "link")]
    others = [node for node in content if not (isinstance(node, dict) and node.get("kind") in ("xref", "link")) and str(node).strip()]
    return links[0] if len(links) == 1 and not others else None


def _words(text: str) -> list[str]:
    return [word for word in WORD.findall(text.replace("'s", "’s"))]


def plain(nodes: list) -> str:
    parts = []
    for node in nodes:
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, dict):
            parts.append(plain(node.get("content", [])) or node.get("key", ""))
    return "".join(parts)


def join_surface(parts: list[str]) -> str:
    text = ""
    for part in parts:
        if not part:
            continue
        if text and part not in NO_SPACE_BEFORE and text[-1] not in NO_SPACE_AFTER and not part.startswith("’s"):
            text += " "
        text += part
    return text


TRAILING_CITATION = re.compile(r"(\s*\[[A-Za-z0-9-]+\])+$")


def normalize_sentence(text: str) -> str:
    text = " ".join(text.replace("'s", "’s").split())
    text = re.sub(r"\s+([,.:;)\]])", r"\1", text)
    text = re.sub(r"([(\[])\s+", r"\1", text)
    text = re.sub(r"\s+’s", "’s", text)
    text = TRAILING_CITATION.sub("", text)
    return text.rstrip(".").strip()
