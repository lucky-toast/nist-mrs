import copy

import pytest

from conftest import SPEC_NAMES, partials

from mrs.partials import combine
from mrs.validate import check_references, validate


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_committed_mrs_is_valid(name):
    document = combine(partials(name))

    assert validate(document) == []
    assert check_references(document) == []


def test_violations_carry_a_friendly_path(quirks_partials):
    document = copy.deepcopy(combine(quirks_partials))
    document["sections"][2]["sections"][0]["content"][0]["content"][1]["kind"] = "bogus"

    [first, *_] = validate(document)

    assert first.friendly_path == "Section 3 CSS › Section 3.1 The hashless hex color quirk › block 1 (paragraph) › inline 2 (bogus) › kind"


def test_unknown_section_references_are_reported(quirks_partials):
    document = copy.deepcopy(combine(quirks_partials))
    example = document["sections"][0]["sections"][1]["content"][0]["items"][3]["content"][1]
    example["content"][1]["target"] = "no-such-section"

    [violation] = check_references(document)

    assert "no-such-section" in violation.message
