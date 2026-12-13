import copy

import pytest

from conftest import SPEC_NAMES, partials, source_html

from mrs.document import MrsDocument
from mrs.extract import extract
from mrs.partials import combine, split
from mrs.postprocess import postprocess
from mrs.render import render
from mrs.verify import compare


def regenerate(document: dict) -> str:
    return postprocess(render(MrsDocument(document))).html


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


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_extraction_check_finds_nothing_lost(name):
    report = compare(source_html(name), regenerate(combine(partials(name))))

    assert report.is_exact, "\n".join(report.diff[:40])


def test_a_changed_word_is_caught_by_the_extraction_check(quirks_html, quirks_partials):
    document = copy.deepcopy(combine(quirks_partials))
    history = document["sections"][0]["sections"][0]["content"][0]
    history["content"][0] = history["content"][0].replace("several", "many")

    report = compare(quirks_html, regenerate(document))

    assert report.text.ratio < 1


def test_a_dropped_link_is_caught_by_the_extraction_check(quirks_html, quirks_partials):
    document = copy.deepcopy(combine(quirks_partials))
    goals = document["sections"][0]["sections"][1]["content"][0]["items"][0]["content"][1]
    goals["content"] = [node if isinstance(node, str) else "".join(node.get("content", [])) for node in goals["content"]]

    report = compare(quirks_html, regenerate(document))

    assert report.links.ratio < 1
