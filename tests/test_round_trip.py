import copy

from mrs.document import MrsDocument
from mrs.extract import extract
from mrs.partials import combine, split
from mrs.postprocess import postprocess
from mrs.render import render
from mrs.verify import compare


def regenerate(document: dict) -> str:
    return postprocess(render(MrsDocument(document))).html


def test_committed_partials_regenerate_the_original_exactly(quirks_html, quirks_partials):
    report = compare(quirks_html, regenerate(combine(quirks_partials)))

    assert report.is_exact, "\n".join(report.diff[:40])


def test_extraction_is_lossless_through_split_and_combine(quirks_html, tmp_path):
    document, unmodeled = extract(quirks_html)
    split(document, tmp_path)

    assert unmodeled == []
    assert combine(tmp_path) == document


def test_committed_partials_match_a_fresh_extraction(quirks_html, quirks_partials):
    document, _ = extract(quirks_html)
    committed = combine(quirks_partials)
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
