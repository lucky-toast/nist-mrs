import copy

import pytest

from conftest import SPEC_NAMES, document, source

from mrs.completeness import measure
from mrs.validate import check_integrity, check_traceability, validate
from mrs.view import render_review


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_mrs_satisfies_the_schema_and_its_references(name):
    mrs = document(name)

    assert validate(mrs) + check_integrity(mrs) == []


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_every_quote_and_anchor_is_in_the_spec(name):
    assert check_traceability(document(name), source(name)) == []


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_every_normative_unit_is_captured(name):
    report = measure(document(name), source(name))

    assert report.complete, [unit.text for capture in report.captures.values() for unit in capture.missing]


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_review_page_shows_every_requirement(name):
    mrs = document(name)
    page = render_review(mrs, source(name), measure(mrs, source(name)))

    assert all(f'id="{requirement["id"]}"' in page for requirement in mrs["requirements"])


def test_an_invented_quote_is_rejected():
    mrs = copy.deepcopy(document("quirks"))
    mrs["requirements"][0]["sources"][0]["quote"] = "In quirks mode, tables must be purple"

    violations = check_traceability(mrs, source("quirks"))

    assert [violation.path for violation in violations] == [f"requirement {mrs['requirements'][0]['id']} › source 1"]


def test_a_dropped_record_leaves_its_statement_uncaptured():
    mrs = copy.deepcopy(document("quirks"))
    dropped = next(requirement for requirement in mrs["requirements"] if requirement["section"] == "the-collapsing-table-quirk")
    mrs["requirements"].remove(dropped)

    report = measure(mrs, source("quirks"))

    assert [unit.section for unit in report.captures["statement"].missing] == ["the-collapsing-table-quirk"]


def test_an_unknown_subject_is_rejected():
    mrs = copy.deepcopy(document("quirks"))
    mrs["requirements"][0]["subject"] = "no-such-concept"

    assert any("no-such-concept" in violation.message for violation in check_integrity(mrs))


def test_the_schema_rejects_an_unknown_obligation_level():
    mrs = copy.deepcopy(document("quirks"))
    mrs["requirements"][0]["level"] = "OUGHT TO"

    assert validate(mrs)


def test_a_repeated_step_needs_a_quote_for_each_occurrence():
    mrs = copy.deepcopy(document("quirks"))
    repeated = "Return the bigger value of size and the normal border box size the element would have according to the CSS specification"
    section = "the-html-element-fills-the-viewport-quirk"
    mrs["requirements"] = [
        requirement for requirement in mrs["requirements"]
        if not (requirement["section"] == section and requirement["sources"][0]["quote"] == repeated)
    ]

    report = measure(mrs, source("quirks"))

    assert [unit.section for unit in report.captures["step"].missing] == [section]
