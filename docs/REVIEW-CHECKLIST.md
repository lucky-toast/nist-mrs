# Review checklist

NIST IR 8616 validates an MRS by having people compare the HTML generated from it with the
original standard. This checklist is that step for this repository. Use it with
`build/<spec>/review.html`, which shows each requirement record beside the spec text it
cites, and with `build/<spec>/completeness.md`.

The review checks requirements, not wording. A record can describe a step in different words
from the spec and still be right. It is wrong if it changes what is required.

## What the tools already check

`mrs build` fails or reports a gap when:

- a record does not satisfy the schema, or names an undefined subject or conformance class;
- a quote does not appear in the section it cites, or an anchor does not exist;
- an RFC 2119 statement, algorithm step, or Web IDL definition has no record.

These checks prove every unit is accounted for and traceable. They cannot tell whether a
record means the right thing. That is what the review is for.

## Intended flow

1. **Model review.** One or more frontier models from a different family than the model that
   authored the records review them first. Useful methods:
   - re-derive the requirements for a section blind, without seeing the records, then diff
     the result against the records;
   - hunt for omissions: normative content that no record captures, especially requirements
     stated without an RFC 2119 keyword;
   - work through the checks below and report each finding with the record id and the spec
     anchor.
2. **Human sign-off.** A person works through the findings and the checklist, then signs off
   the spec. For now, every spec needs this final sign-off.

## Core checks, for every spec

- [ ] **Nothing missing.** Every normative statement in the spec has a record, including
      requirements stated without a keyword (definitions that constrain values, "is" and
      "are" rules, table entries).
- [ ] **Nothing added.** No record asserts something the spec does not require. Summaries do
      not add conditions, defaults, or outcomes of their own.
- [ ] **Obligation levels are right.** MUST has not become SHOULD, MUST NOT has not become
      MAY, and `levelBasis` is `keyword` only where the text uses an RFC 2119 word.
- [ ] **Conditions match.** Each condition holds exactly when the spec says the requirement
      applies, including negations and "otherwise" branches, and the expression tree agrees
      with the summary.
- [ ] **Effects match.** Each effect states what the spec says happens: the right value, the
      right target, the right error, and the right failure.
- [ ] **Scope matches.** Each record applies to the right subject and conformance class: the
      right algorithm, structure, or interface, and the right party (implementation, content,
      user interface, or another specification).
- [ ] **Cross-references resolve correctly.** Subjects, anchors, and the terms named in
      conditions and effects point at the concepts the spec means, including terms defined in
      other specs.

## Checks by spec type

Not every check applies to every spec. Mark the ones that do not apply as such.

### Algorithms

- [ ] The same steps, in the same order.
- [ ] The same branches, with every "otherwise" accounted for.
- [ ] The same loops, jumps, and termination.
- [ ] The same failure paths: where the algorithm returns failure, throws, or reports a
      validation error, and whether it continues afterwards.

### Data formats and grammars

- [ ] The records accept the same inputs the spec accepts and reject the same inputs it
      rejects, including edge cases (empty input, boundary values, code point ranges).
- [ ] Defaults, ranges, and nullability of fields match the spec's definitions.

### Web IDL and API surfaces

- [ ] Every interface member is present, with the right kind (constructor, method,
      attribute, static, stringifier, iterable).
- [ ] Types, nullability, optional arguments, and read-only flags match the IDL.
- [ ] Getter, setter, and method behavior matches the member's steps.

### Specs that depend on other specs

- [ ] Each assumption about a dependency is stated explicitly, for example that a called
      algorithm from another spec returns failure or a value of a given type.
- [ ] Calls into other specs name the right algorithm and pass the right arguments.

## Problems in the spec itself

Record anything in the spec that is ambiguous, contradictory, or underspecified, so it is not
silently resolved by a record. Note how the records handle it.

| Section | Anchor | Problem | How the records handle it | Reported upstream |
|---|---|---|---|---|
| | | | | |

## Sign-off

| Spec | Commit | Model review (model, date) | Human sign-off (name, date) | Notes |
|---|---|---|---|---|
| Quirks Mode | | | | |
| URL | | | | |
