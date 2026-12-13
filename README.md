# nist-mrs

Independent implementation of the NIST Machine-Readable Specification (MRS) framework described in NIST IR 8616. https://doi.org/10.6028/NIST.IR.8616

NIST turned the ANSI/NIST-ITL 1-2025 standard into structured JSON, validated it against
a JSON Schema, and regenerated the human-readable HTML from that JSON alone to prove nothing
was lost. This project applies the same process to WHATWG standards and automates the final
comparison with the original.

```
spec HTML ─extract─▶ MRS partials ─combine─▶ MRS ─validate─▶ render ─postprocess─▶ HTML ─verify─▶ report
```

## Quick start

```sh
uv sync
uv run mrs build specs/quirks --strict
```

`build` combines the partial JSON files in `specs/quirks/mrs/`, validates them against
[`mrs.schema.json`](src/mrs/schema/mrs.schema.json), renders HTML from the MRS alone,
post-processes it, and compares it with the original in `specs/quirks/source/`. Outputs land
in `build/quirks/`:

| File | What it is |
|---|---|
| `quirks.mrs.json` | The combined machine-readable specification |
| `quirks.html` | The spec regenerated from the MRS |
| `requirements.html` | Every normative requirement with its level and condition |
| `fidelity-report.md` | Scores and the canonical diff against the original |

## Commands

| Command | Stage |
|---|---|
| `mrs extract <spec.html> <dir>` | Bootstrap partial files from a rendered spec. After this the partials are the source of truth. |
| `mrs combine <dir> -o <mrs.json>` | Merge partials into one document |
| `mrs validate <mrs.json>` | Schema validation with friendly paths such as `Section 3 CSS › Section 3.1 … › block 1 (paragraph)` |
| `mrs render <mrs.json> -o <out.html>` | Render and post-process HTML from the MRS only |
| `mrs verify <original.html> <regenerated.html>` | Canonical DOM comparison |
| `mrs build <spec dir>` | All of the above, in order |

## The model

| Level | Holds |
|---|---|
| Spec | Title, status, metadata, abstract |
| Sections | Number, title, flags, nested sections, content blocks |
| Blocks | Paragraphs, lists, definition lists, containers, tables, and preformatted Web IDL or code |
| Inline | Text, definitions, links to defined terms, section and bibliography references, formatting |
| Shared tables | Cross-references to other specs, bibliography, requirements |

Anything that can be derived is generated rather than stored: section numbers in headings,
the table of contents, self-links, `ref-for-…` back-reference ids, section-reference link
text, the index of local and external terms, and the IDL index. Requirements carry an `appliesWhen` predicate in the abstract syntax tree
shape from NIST IR 8616 Appendix A.2.

See [docs/PLAN.md](docs/PLAN.md) for how each stage maps to the NIST process and
[docs/VERIFICATION.md](docs/VERIFICATION.md) for what "exact match" means.

## Test subjects

| Spec | Source | Status |
|---|---|---|
| [Quirks Mode](https://quirks.spec.whatwg.org/) | `specs/quirks` | Exact match |
| [Console](https://console.spec.whatwg.org/) | `specs/console` | Exact match |
| [Storage](https://storage.spec.whatwg.org/) | `specs/storage` | Exact match |
| [Fullscreen API](https://fullscreen.spec.whatwg.org/) | `specs/fullscreen` | Exact match |
| [Compatibility](https://compat.spec.whatwg.org/) | `specs/compat` | Exact match |
| [Notifications API](https://notifications.spec.whatwg.org/) | `specs/notifications` | Exact match |
| [MIME Sniffing](https://mimesniff.spec.whatwg.org/) | `specs/mimesniff` | Exact match |
| [XMLHttpRequest](https://xhr.spec.whatwg.org/) | `specs/xhr` | Exact match |
| [Infra](https://infra.spec.whatwg.org/) | `specs/infra` | Exact match |
| [Encoding](https://encoding.spec.whatwg.org/) | `specs/encoding` | Text, links, and anchors exact; 4 id-numbering lines differ ([known gaps](specs/encoding/KNOWN_GAPS.md)) |
| [URL](https://url.spec.whatwg.org/) | `specs/url` | Exact match |

Each source is rendered locally from the upstream Bikeshed file at a pinned commit; see the
`SOURCE.md` beside it. To add a spec, render it the same way into
`specs/<name>/source/<name>.html`, run `mrs extract`, then `mrs build`.

## Known limitations

- Extraction reads Bikeshed output. Specs built with other tools (Wattsi for HTML, ReSpec
  for W3C) need their own extractor; the MRS, renderer, and verifier stay the same.
- Requirements are found by RFC 2119 keywords at paragraph level. Conditions are recognised
  only for the "In quirks mode …" pattern so far; the AST supports far more.
- Verification normalizes whitespace and ignores scripts, styles, and Bikeshed's hashed
  panel ids. See [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Development

```sh
uv run pytest
```
