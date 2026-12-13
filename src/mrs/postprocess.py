from collections import Counter
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

CIRCLED_DIGITS = "⓪①②③④⑤⑥⑦⑧⑨"


@dataclass
class PostprocessResult:
    html: str
    backreferences: int
    broken_anchors: list[str] = field(default_factory=list)


def circled(number: int) -> str:
    return "".join(CIRCLED_DIGITS[int(digit)] for digit in str(number))


def assign_backreference_ids(document: BeautifulSoup) -> int:
    seen: Counter = Counter()
    assigned = 0
    for anchor in document.select("a[data-link-type][href]"):
        if anchor["data-link-type"] == "biblio" or anchor.has_attr("id"):
            continue
        fragment = anchor["href"].partition("#")[2]
        base = f"ref-for-{fragment}"
        count = seen[base]
        anchor["id"] = base if count == 0 else f"{base}{circled(count)}"
        seen[base] += 1
        assigned += 1
    return assigned


def broken_internal_anchors(document: BeautifulSoup) -> list[str]:
    ids = {element["id"] for element in document.find_all(id=True)}
    return sorted(
        {
            anchor["href"]
            for anchor in document.find_all("a", href=True)
            if anchor["href"].startswith("#") and anchor["href"][1:] not in ids
        }
    )


def postprocess(html: str) -> PostprocessResult:
    document = BeautifulSoup(html, "html5lib")
    assigned = assign_backreference_ids(document)
    return PostprocessResult(
        html="<!doctype html>\n" + str(document.html) + "\n",
        backreferences=assigned,
        broken_anchors=broken_internal_anchors(document),
    )
