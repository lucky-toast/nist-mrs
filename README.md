# nist-mrs

Independent implementation of the NIST Machine-Readable Specification (MRS) framework described in NIST IR 8616. https://doi.org/10.6028/NIST.IR.8616

NIST turned the ANSI/NIST-ITL 1-2025 standard into structured JSON so that software can use
what the standard requires: its data elements, conditions, and constraints. They validated
the JSON against a JSON Schema and generated a human-readable view from it to review the
result. This project applies the same process to WHATWG standards. It captures each spec's
definitions, algorithms, conformance statements, and Web IDL as data, and it measures how
much of that data is real structure rather than copied prose.

```
spec HTML ─extract─▶ MRS partials ─combine─▶ document ─derive─▶ requirements model ─render─▶ review view
                                                                        │
                                       original spec ─────────────── coverage check
```

## Quick start

```sh
uv sync
uv run mrs build specs/url
```

`build` combines the partial JSON files in `specs/url/mrs/`, validates them, derives the
requirements model, validates it against
[`requirements.schema.json`](src/mrs/schema/requirements.schema.json), renders a review page
from the model alone, and checks it against the original in `specs/url/source/`.

| Output | What it is |
|---|---|
| `specs/url/requirements.json` | The requirements model (committed, so it can be browsed and diffed) |
| `build/url/requirements.html` | Review page generated only from the model |
| `build/url/coverage-report.md` | Coverage and formalization scores, and anything missing |
| `build/url/extraction-check.md` | Confirms the extractor lost nothing (see below) |

## What the model holds

| Part | Holds |
|---|---|
| Definitions | Every term the spec defines: id, linking texts, kind, owner, section, defining sentence |
| Algorithms | Name, owner, parameters, and an ordered tree of steps, including state-machine cases |
| Steps | Kind (`let`, `set`, `if`, `append`, `return`, `validationError`, …) with variables, values, and conditions as expression trees |
| Conformance | RFC 2119 statements with their level and, where derivable, an `appliesWhen` predicate |
| Web IDL | Each IDL block |

Expressions and conditions use the abstract syntax tree from NIST IR 8616 Appendix A.2,
extended with the shapes WHATWG prose needs (member access, algorithm calls, predicates such
as "url includes credentials"). Wording the grammar cannot parse is kept as a `prose` node,
so it is never lost and never counted as formal. See
[docs/REQUIREMENTS-MODEL.md](docs/REQUIREMENTS-MODEL.md).

## How it is checked

- **Coverage.** Definitions, algorithm steps, and IDL blocks are enumerated independently in
  the original and in the generated view. Every one must be present, or the build fails and
  lists what is missing.
- **Formalization.** A step counts as formal only when its structure has no prose left in it
  and the sentence regenerated from that structure matches the original wording.

Current results:

| Spec | Definitions | Steps covered | Steps formalized | Conditions formalized |
|---|---|---|---|---|
| [URL](https://url.spec.whatwg.org/) | 215 / 215 | 556 / 556 | 47% | 50% |
| [Quirks Mode](https://quirks.spec.whatwg.org/) | 1 / 1 | 16 / 16 | 6% | 0% |

Coverage is complete for both specs. Formalization is the honest measure of progress: about
half of URL's algorithm steps are fully machine-readable today, and the rest are captured as
prose with their term references. Quirks Mode is mostly CSS layout prose ("the size of the
initial containing block in the block flow direction"), which this grammar does not attempt
yet.

## The extraction check

The first stage extracts each spec into a document-shaped MRS (sections, blocks, inline
content). Re-rendering that layer reproduces the original page, which proves extraction is
lossless. It says nothing about requirements, because prose passes through it as text, so it
is reported only as a check on the extractor. See [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Commands

| Command | Stage |
|---|---|
| `mrs extract <spec.html> <dir>` | Bootstrap partial files from a rendered spec |
| `mrs combine <dir> -o <mrs.json>` | Merge partials into one document |
| `mrs validate <mrs.json>` | Schema validation with friendly paths |
| `mrs render <mrs.json> -o <out.html>` | Re-render the document layer (extraction check) |
| `mrs verify <original.html> <regenerated.html>` | Canonical DOM comparison (extraction check) |
| `mrs build <spec dir>` | The full workflow above |

## Test subjects

Each source is rendered locally from the upstream Bikeshed file at a pinned commit; see the
`SOURCE.md` beside it. To add a spec, render it the same way into
`specs/<name>/source/<name>.html`, run `mrs extract`, then `mrs build`.

## Known limitations

- Extraction reads Bikeshed output. Specs built with other tools (Wattsi for HTML, ReSpec
  for W3C) need their own extractor.
- The step grammar covers the common WHATWG algorithm phrasings. Compound English
  ("append X, followed by Y, to Z"), inline alternatives ("A if B; otherwise C"), and CSS
  layout prose stay as `prose` nodes.
- Conformance conditions are recognised only for the "In quirks mode …" pattern so far.

## Development

```sh
uv run pytest
```
