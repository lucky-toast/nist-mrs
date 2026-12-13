# nist-mrs

Independent implementation of the NIST Machine-Readable Specification (MRS) framework described in NIST IR 8616. https://doi.org/10.6028/NIST.IR.8616

NIST turned the requirements of the ANSI/NIST-ITL 1-2025 standard into structured JSON,
validated it against a JSON Schema, and generated a readable view from that JSON for people
to check against the original. This project does the same for WHATWG standards.

The MRS keeps a spec's **requirements**, not its wording. Each requirement record says what
it applies to, who must conform, the obligation level, when it applies, and what must
happen, and it quotes the spec passage it captures. Writing the records is an authoring
step done by a person or an LLM; the tooling validates them, traces them back to the spec,
measures how complete they are, and renders them for review.

```
original spec ──(authoring: a person or an LLM)──▶ MRS partials ──combine──▶ MRS
MRS ──validate──▶ trace quotes to the spec ──▶ completeness report ──render──▶ review page
```

## Quick start

```sh
uv sync
uv run mrs build specs/url
```

| Output | What it is |
|---|---|
| `build/url/url.mrs.json` | The combined MRS |
| `build/url/review.html` | Each requirement rendered from the MRS, beside the spec text it cites |
| `build/url/completeness.md` | What share of the spec's normative units are captured, and what is missing |

## A requirement record

```json
{
  "id": "basic-url-parser.scheme-start.ascii-alpha",
  "subject": "concept-basic-url-parser",
  "conformanceClass": "implementation",
  "level": "MUST",
  "levelBasis": "algorithm",
  "condition": {
    "summary": "c is an ASCII alpha.",
    "expression": { "kind": "logical", "op": "and", "args": [
      { "kind": "comparison", "op": "eq", "left": { "kind": "ref", "path": "state" }, "right": { "kind": "literal", "value": "scheme start state", "valueType": "state" } },
      { "kind": "call", "function": "isASCIIAlpha", "args": [{ "kind": "ref", "path": "c" }] }
    ] }
  },
  "effects": [
    { "kind": "appends", "summary": "Append the lowercased c to buffer.", "target": "buffer" },
    { "kind": "transitions", "summary": "Set the state to the scheme state.", "target": "state" }
  ],
  "sources": [{ "anchor": "scheme-start-state", "quote": "If c is an ASCII alpha, append c, lowercased, to buffer, and set state to scheme state." }]
}
```

Concepts (data structures and their fields, value sets, algorithms, state machines, and Web
IDL interfaces) give requirements something to refer to. The schema is
[`mrs.schema.json`](src/mrs/schema/mrs.schema.json); conditions use the expression tree from
NIST IR 8616 Appendix A.2.

## Checks

- **Schema and references.** Every record satisfies the schema, ids are unique, and every
  subject and conformance class is defined.
- **Traceability.** Every quote appears in the section it claims, and every anchor exists in
  the spec. An invented or misattributed requirement fails the build.
- **Completeness.** Every RFC 2119 statement, algorithm step, and Web IDL definition in the
  spec is found independently of the MRS, and each must be captured by a record.

| Spec | Requirements | Concepts | Statements | Algorithm steps | Web IDL |
|---|---|---|---|---|---|
| [URL](https://url.spec.whatwg.org/) | 579 | 154 | 49 / 49 | 556 / 556 | 28 / 28 |
| [Quirks Mode](https://quirks.spec.whatwg.org/) | 29 | 18 | 13 / 13 | 16 / 16 | none |

Passing the checks means everything is accounted for and traceable. Whether each record says
the right thing is judged on the review page, as in NIST's process: models from a different
family than the author review first, and a person signs off, using
[docs/REVIEW-CHECKLIST.md](docs/REVIEW-CHECKLIST.md).

## Commands

| Command | Stage |
|---|---|
| `mrs index <spec dir> [--section id] [--text]` | Authoring worklist: a section's text and the units to capture |
| `mrs combine <partials dir> -o <mrs.json>` | Merge partials into one MRS |
| `mrs validate <spec dir>` | Schema, references, and traceability |
| `mrs check <spec dir> [--missing]` | Completeness |
| `mrs render <spec dir> -o <review.html>` | Review page |
| `mrs build <spec dir>` | All of the above |

See [docs/PROJECT-SPEC.md](docs/PROJECT-SPEC.md) for what this project is meant to be,
[docs/AUTHORING.md](docs/AUTHORING.md) for how records are written, and
[docs/PLAN.md](docs/PLAN.md) for how each stage maps to the NIST process.

## Test subjects

Each source is rendered locally from the upstream Bikeshed file at a pinned commit; see the
`SOURCE.md` beside it. The URL records were authored by an LLM, section by section, and
checked with the tools above.

## Known limitations

- The source index reads Bikeshed output. Specs built with Wattsi or ReSpec need their own
  indexer; the MRS and its checks stay the same.
- Completeness counts statements, steps, and IDL definitions. Definitions and descriptive
  prose that carry requirements without a keyword are captured where authors saw them, but
  are not counted.
- Expression trees use helper predicates (for example `isASCIIAlpha`) named after spec terms
  that the MRS does not yet define as concepts.

## Development

```sh
uv run pytest
```
