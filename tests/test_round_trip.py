import copy

import pytest

from conftest import SPEC_NAMES, has_known_gaps, partials, source_html

from mrs.document import MrsDocument
from mrs.extract import extract
from mrs.partials import combine, split
from mrs.postprocess import postprocess
from mrs.render import render
from mrs.verify import compare


def regenerate(document: dict) -> str:
    return postprocess(render(MrsDocument(document))).html


@pytest.mark.parametrize(
    "name",
    [pytest.param(name, marks=pytest.mark.xfail(reason="see KNOWN_GAPS.md", strict=True)) if has_known_gaps(name) else name for name in SPEC_NAMES],
)
def test_committed_partials_regenerate_the_original_exactly(name):
    report = compare(source_html(name), regenerate(combine(partials(name))))

    assert report.is_exact, "\n".join(report.diff[:40])


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_extraction_is_lossless_through_split_and_combine(name, tmp_path):
    document, _ = extract(source_html(name))
    split(document, tmp_path)

    assert combine(tmp_path) == document


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_committed_partials_match_a_fresh_extraction(name):
    document, _ = extract(source_html(name))
    committed = combine(partials(name))
    committed.pop("requirements")

    assert committed == document


def test_a_changed_word_in_the_mrs_is_caught_by_verification(quirks_html, quirks_partials):
    document = copy.deepcopy(combine(quirks_partials))
    history = document["sections"][0]["sections"][0]["content"][0]
    history["content"][0] = history["content"][0].replace("several", "many")

    report = compare(quirks_html, regenerate(document))

    assert not report.is_exact
    assert report.text.ratio < 1


def test_a_dropped_link_is_caught_by_verification(quirks_html, quirks_partials):
    document = copy.deepcopy(combine(quirks_partials))
    goals = document["sections"][0]["sections"][1]["content"][0]["items"][0]["content"][1]
    goals["content"] = [node if isinstance(node, str) else "".join(node.get("content", [])) for node in goals["content"]]

    report = compare(quirks_html, regenerate(document))

    assert report.links.ratio < 1


@pytest.mark.parametrize("name", [name for name in SPEC_NAMES if has_known_gaps(name)])
def test_specs_with_known_gaps_still_match_text_and_links(name):
    report = compare(source_html(name), regenerate(combine(partials(name))))

    assert report.text.ratio == report.links.ratio == report.ids.ratio == 1
