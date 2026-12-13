import copy
import json
from functools import cache

import pytest

from conftest import SPEC_NAMES, SPECS, partials, source_html

from mrs.document import MrsDocument
from mrs.model.coverage import measure
from mrs.model.derive import derive_model, iter_steps
from mrs.model.steps import parse_step, say_step
from mrs.model.tokens import normalize_sentence, tokenize
from mrs.model.view import render_view
from mrs.partials import combine
from mrs.validate import validate_model


@cache
def model_of(name: str) -> dict:
    return derive_model(MrsDocument(combine(partials(name))))


def all_steps(model: dict) -> list[dict]:
    return [step for algorithm in model["algorithms"] for step in iter_steps(algorithm["steps"])]


def var(name: str) -> dict:
    return {"kind": "var", "content": [name]}


def link(text: str) -> dict:
    return {"kind": "xref", "href": f"#{text.replace(' ', '-')}", "content": [text]}


def step_from(*content) -> dict:
    return parse_step(tokenize(list(content)))


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_committed_model_is_up_to_date(name):
    committed = json.loads((SPECS / name / "requirements.json").read_text(encoding="utf-8"))

    assert committed == model_of(name), "run `mrs build` to refresh requirements.json"


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_model_satisfies_its_schema(name):
    assert validate_model(model_of(name)) == []


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_every_requirement_unit_is_accounted_for(name):
    model = model_of(name)
    report = measure(source_html(name), render_view(model), model)

    assert report.complete, report.definitions.missing + report.steps.missing


@pytest.mark.parametrize("name", SPEC_NAMES)
def test_formal_steps_regenerate_their_source_wording(name):
    mismatches = [
        (step["source"], say_step(step))
        for step in all_steps(model_of(name))
        if step["formal"] and normalize_sentence(say_step(step)) != step["source"]
    ]

    assert mismatches == []


def test_a_dropped_step_is_reported_missing():
    model = copy.deepcopy(model_of("url"))
    dropped = model["algorithms"][0]["steps"].pop()

    report = measure(source_html("url"), render_view(model), model)

    assert not report.complete
    assert dropped["source"] in report.steps.missing


def test_conditional_with_code_point_and_compound_assignment():
    step = step_from("If ", var("c"), " is U+003F (?), then set ", var("url"), "’s ", link("query"), " to the empty string and ", var("state"), " to ", link("query state"))

    assert step["condition"] == {
        "kind": "comparison",
        "op": "eq",
        "left": {"kind": "ref", "scope": "context", "name": "c"},
        "right": {"kind": "literal", "value": "U+003F", "valueType": "codePoint", "text": "U+003F (?)"},
        "returnType": "boolean",
    }
    assert step["then"]["kind"] == "compound"
    assert [part["kind"] for part in step["then"]["parts"]] == ["set", "set"]
    assert say_step(step) == "If c is U+003F (?), then set url’s query to the empty string and state to query state"


def test_validation_error_then_return_failure():
    step = step_from("If ", var("port"), " is failure, ", link("port-invalid"), " ", link("validation error"), ", return failure")

    assert step["then"]["kind"] == "compound"
    assert [part["kind"] for part in step["then"]["parts"]] == ["validationError", "return"]


def test_linked_predicate_becomes_a_predicate_node():
    step = step_from("If ", var("url"), " ", link("includes credentials"), ", then return true")

    assert step["condition"]["kind"] == "predicate"
    assert step["condition"]["phrase"]["text"] == "includes credentials"


def test_unparsed_wording_stays_as_prose_and_is_not_formal():
    step = step_from("Let ", var("size"), " be the size of the ", link("initial containing block"))

    assert step["value"]["kind"] == "prose"
