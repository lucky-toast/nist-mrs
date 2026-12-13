from mrs.document import MrsDocument
from mrs.partials import combine
from mrs.requirements import describe_expression, document_mode_condition, extract_requirements

QUIRKS = {"kind": "xref", "href": "https://dom.spec.whatwg.org/#concept-document-quirks", "linkType": "dfn", "content": ["quirks mode"]}
LIMITED = {"kind": "xref", "href": "https://dom.spec.whatwg.org/#concept-document-limited-quirks", "linkType": "dfn", "content": ["limited-quirks mode"]}


def test_document_mode_prefix_becomes_a_predicate():
    condition = document_mode_condition(["In ", QUIRKS, " and ", LIMITED, ", a box must do things."])

    assert describe_expression(condition) == "DOCUMENT_MODE ∈ {quirks, limited-quirks}"


def test_sentences_without_a_mode_prefix_have_no_predicate():
    assert document_mode_condition(["The value must be zero."]) is None


def test_requirements_skip_notes_examples_and_non_normative_sections(quirks_partials):
    requirements = extract_requirements(MrsDocument(combine(quirks_partials)))
    sections = {requirement["section"] for requirement in requirements}

    assert "goals" not in sections
    assert "the-text-decoration-doesnt-propagate-into-tables-quirk" in sections
    assert all(requirement["level"] in ("MUST", "MUST NOT", "SHOULD", "SHOULD NOT", "MAY") for requirement in requirements)
