import difflib
import re
from collections import Counter
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

IGNORED_TAGS = frozenset({"script", "style", "template"})
WHITESPACE = re.compile(r"\s+")
BIKESHED_HASH_ID = re.compile(r"^[0-9a-f]{8}$")


@dataclass(frozen=True)
class Score:
    matched: int
    total: int

    @property
    def ratio(self) -> float:
        return 1.0 if self.total == 0 else self.matched / self.total


@dataclass
class FidelityReport:
    structure: Score
    text: Score
    links: Score
    ids: Score
    diff: list[str] = field(default_factory=list)

    @property
    def is_exact(self) -> bool:
        return not self.diff

    def summary(self) -> str:
        rows = [
            ("Structure", self.structure),
            ("Text", self.text),
            ("Links", self.links),
            ("Anchors", self.ids),
        ]
        lines = [f"  {name:<10} {score.ratio:8.2%}  ({score.matched}/{score.total})" for name, score in rows]
        verdict = "exact match" if self.is_exact else f"{len(self.diff)} differing diff lines"
        return "\n".join([*lines, f"  Verdict    {verdict}"])


def collapse(text: str) -> str:
    return WHITESPACE.sub(" ", text).strip()


def _kept_attributes(element: Tag) -> list[tuple[str, str]]:
    attributes = []
    for name, value in element.attrs.items():
        if name == "id" and BIKESHED_HASH_ID.match(value or ""):
            continue
        rendered = " ".join(sorted(value)) if isinstance(value, list) else value
        attributes.append((name, collapse(rendered or "")))
    return sorted(attributes)


def canonical_lines(element: Tag, depth: int = 0) -> list[str]:
    lines = []
    for child in element.children:
        if isinstance(child, Comment):
            continue
        if isinstance(child, NavigableString):
            text = collapse(str(child))
            if text:
                lines.append(f"{'  ' * depth}{text!r}")
            continue
        if not isinstance(child, Tag) or child.name in IGNORED_TAGS:
            continue
        attributes = "".join(f' {name}="{value}"' for name, value in _kept_attributes(child))
        lines.append(f"{'  ' * depth}<{child.name}{attributes}>")
        lines.extend(canonical_lines(child, depth + 1))
    return lines


def _body(html: str) -> Tag:
    document = BeautifulSoup(html, "html5lib")
    return document.body or document


def _text_tokens(body: Tag) -> list[str]:
    tokens = []
    for string in body.find_all(string=True):
        if isinstance(string, Comment) or string.parent.name in IGNORED_TAGS:
            continue
        tokens.extend(collapse(str(string)).split())
    return tokens


def _links(body: Tag) -> Counter:
    return Counter(
        (anchor.get("href"), collapse(anchor.get_text()))
        for anchor in body.find_all("a")
        if not anchor.find_parent(IGNORED_TAGS)
    )


def _ids(body: Tag) -> Counter:
    return Counter(
        element["id"]
        for element in body.find_all(id=True)
        if not BIKESHED_HASH_ID.match(element["id"]) and not element.find_parent(IGNORED_TAGS)
    )


def _sequence_score(expected: list[str], actual: list[str]) -> Score:
    matcher = difflib.SequenceMatcher(a=expected, b=actual, autojunk=False)
    matched = sum(block.size for block in matcher.get_matching_blocks())
    return Score(matched, max(len(expected), len(actual)))


def _multiset_score(expected: Counter, actual: Counter) -> Score:
    matched = sum((expected & actual).values())
    return Score(matched, max(sum(expected.values()), sum(actual.values())))


def compare(original_html: str, regenerated_html: str) -> FidelityReport:
    original = _body(original_html)
    regenerated = _body(regenerated_html)
    original_lines = canonical_lines(original)
    regenerated_lines = canonical_lines(regenerated)
    diff = [
        line
        for line in difflib.unified_diff(
            original_lines, regenerated_lines, "original", "regenerated", n=2, lineterm=""
        )
    ]
    return FidelityReport(
        structure=_sequence_score(original_lines, regenerated_lines),
        text=_sequence_score(_text_tokens(original), _text_tokens(regenerated)),
        links=_multiset_score(_links(original), _links(regenerated)),
        ids=_multiset_score(_ids(original), _ids(regenerated)),
        diff=diff,
    )
