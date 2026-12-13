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
    anchors = [anchor for anchor in document.find_all("a", href=True) if not anchor.has_attr("id") and not in_generated_listing(anchor)]
    links = [anchor for anchor in anchors if is_link_reference(anchor)]
    heading_self_links = [anchor for anchor in anchors if is_dfn_heading_self_link(anchor)]
    for anchor in links + heading_self_links:
        base = f"ref-for-{anchor['href'].partition('#')[2]}"
        count = seen[base]
        anchor["id"] = base if count == 0 else f"{base}{circled(count)}"
        seen[base] += 1
    return len(links) + len(heading_self_links)


def is_link_reference(anchor) -> bool:
    return anchor.has_attr("data-link-type") and anchor["data-link-type"] != "biblio"


def is_dfn_heading_self_link(anchor) -> bool:
    return "self-link" in anchor.get("class", []) and anchor.parent.has_attr("data-dfn-type")


def in_generated_listing(anchor) -> bool:
    for heading in anchor.find_all_previous(["h2"], limit=1):
        return heading.get("id") == "idl-index"
    return False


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
