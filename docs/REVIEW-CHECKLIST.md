# Review checklist

**Version:** 1.0

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-13 | First version: core, algorithm, data format, Web IDL, and dependency checks; spec problems; sign-off. |

NIST IR 8616 validates an MRS by having people compare the HTML generated from it with the
original standard. This checklist is that step for this repository. Use it with
`build/<spec>/review.html`, which shows each requirement record beside the spec text it
cites, and with `build/<spec>/completeness.md`.

The review checks requirements, not wording. A record can describe a step in different words
from the spec and still be right. It is wrong if it changes what is required.

## Who uses it

The same checklist is used by every reviewer: the model reviewers and the person who signs off.
Each item is a question with a yes-or-no answer. Answer every applicable item with **Pass** or
**Flag**, or mark it **N/A** when it does not apply to the spec. Every flag needs a note naming
the record id or the spec anchor, and what is wrong. Add any other observation under the notes
for that group.

## What the tools already check

`mrs build` fails or reports a gap when:

- a record does not satisfy the schema, or names an undefined subject or conformance class;
- a quote does not appear in the section it cites, or an anchor does not exist;
- an RFC 2119 statement, algorithm step, or Web IDL definition has no record.

These checks prove every unit is accounted for and traceable. They cannot tell whether a
record means the right thing. That is what the review is for.

## Workflow

1. **Author.** A person or an LLM writes the records ([AUTHORING.md](AUTHORING.md)) until
   `mrs build` passes and `completeness.md` shows no gaps.
2. **Model review.** One or more frontier models from a different family than the author
   answer this checklist. Useful methods:
   - re-derive the requirements for a section blind, without seeing the records, then diff
     the result against the records;
   - hunt for omissions, especially requirements stated without an RFC 2119 keyword.
3. **Fix.** The author resolves every flag, or records why it stands.
4. **Human sign-off.** A person answers this checklist with the model findings at hand and
   signs off the spec. For now, every spec needs this.
5. **Retrospective.** After each spec run, list the problems reviewers found that no checklist
   item asked about. Add or sharpen an item for each, raise the version (minor for a new or
   reworded item, major for a change in how reviews are answered), and add a changelog line.

## Core checks, for every spec

| # | Question | Pass / Flag / N/A | Notes |
|---|---|---|---|
| C1 | Does every normative statement in the spec have a record, including requirements stated without a keyword (constraining definitions, "is" and "are" rules, table entries)? | | |
| C2 | Is every record backed by the spec, with no condition, default, or outcome the spec does not state? | | |
| C3 | Does every record have the spec's obligation level (no MUST turned into SHOULD, no MUST NOT turned into MAY)? | | |
| C4 | Is `levelBasis` `keyword` only where the cited text uses an RFC 2119 word? | | |
| C5 | Does every condition hold exactly when the spec says the requirement applies, including negations and "otherwise" branches? | | |
| C6 | Does every condition's expression tree say the same as its summary? | | |
| C7 | Does every effect state what the spec says happens: the right value, target, error, and failure? | | |
| C8 | Does every record apply to the right subject (algorithm, structure, or interface)? | | |
| C9 | Does every record name the right conformance class (implementation, content, user interface, or another specification)? | | |
| C10 | Do subjects, anchors, and the terms in conditions and effects point at the concepts the spec means, including terms from other specs? | | |

Notes:

## Algorithms

| # | Question | Pass / Flag / N/A | Notes |
|---|---|---|---|
| A1 | Do the records cover the same steps as the spec? | | |
| A2 | Can the steps be followed in the spec's order from the records? | | |
| A3 | Is every branch present, with every "otherwise" accounted for? | | |
| A4 | Do loops, jumps, and termination match the spec? | | |
| A5 | Do failure paths match: where the algorithm returns failure, throws, or reports a validation error, and whether it continues afterwards? | | |

Notes:

## Data formats and grammars

| # | Question | Pass / Flag / N/A | Notes |
|---|---|---|---|
| D1 | Would the records accept every input the spec accepts? | | |
| D2 | Would the records reject every input the spec rejects, including edge cases (empty input, boundary values, code point ranges)? | | |
| D3 | Do field defaults, ranges, and nullability match the spec's definitions? | | |

Notes:

## Web IDL and API surfaces

| # | Question | Pass / Flag / N/A | Notes |
|---|---|---|---|
| I1 | Is every interface member present, with the right kind (constructor, method, attribute, static, stringifier, iterable)? | | |
| I2 | Do types, nullability, optional arguments, and read-only flags match the IDL? | | |
| I3 | Does each getter, setter, and method record match the member's steps? | | |

Notes:

## Dependencies on other specs

| # | Question | Pass / Flag / N/A | Notes |
|---|---|---|---|
| X1 | Is each assumption about a dependency stated explicitly, such as what a called algorithm from another spec returns? | | |
| X2 | Does each call into another spec name the right algorithm and pass the right arguments? | | |

Notes:

## Problems in the spec itself

Record anything in the spec that is ambiguous, contradictory, or underspecified, so it is not
silently resolved by a record. Note how the records handle it.

| Section | Anchor | Problem | How the records handle it | Reported upstream |
|---|---|---|---|---|
| | | | | |

## Sign-off

| Spec | Spec commit | Checklist version | Reviewer (model or person) | Role | Date | Result |
|---|---|---|---|---|---|---|
| Quirks Mode | | | | | | |
| URL | | | | | | |
