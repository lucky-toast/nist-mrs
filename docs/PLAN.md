# Plan: replicating the NIST IR 8616 MRS process

## What NIST built

NIST IR 8616 describes a machine-readable specification (MRS) for ANSI/NIST-ITL 1-2025:

1. Requirements are extracted from the prose standard into JSON that mirrors the
   standard's own hierarchy (records, fields, subfields, and information items).
2. A strongly typed JSON Schema defines every level, reuses shared definitions, keeps
   regular expressions in one pattern library, and encodes conditional logic as a
   kind-discriminated abstract syntax tree (literal, ref, call, comparison, logical,
   and math nodes).
3. The data is kept as modular partial JSON files. A batch workflow merges the
   partials, validates the result against the schema (reporting a human-readable
   "friendly path" to any violation), transforms the validated JSON into HTML, and
   post-processes that HTML (automatic hyperlinks, markup clean-up).
4. The HTML transform is isolated from the narrative source. Because it reads only
   the JSON, a faithful reconstruction proves the JSON captured the requirements.
   NIST compares the generated HTML with the original by eye.

> **Update.** The goal is capturing requirements as data, not regenerating page markup.
> The pipeline below now ends in a requirements model and a coverage check; the markup
> round-trip survives only as a check on extraction. See
> [REQUIREMENTS-MODEL.md](REQUIREMENTS-MODEL.md).

## What this repository does

The same pipeline, applied to WHATWG specifications instead of ANSI/NIST-ITL, with
one addition: the comparison with the original is automated.

```
spec HTML ──extract──▶ MRS partials ──combine──▶ MRS document ──validate──▶
          ──render──▶ HTML ──postprocess──▶ regenerated spec ──verify──▶ fidelity report
```

| Stage | NIST IR 8616 | Here |
|---|---|---|
| Extract | Manual, by experts | `mrs extract` bootstraps partials from the rendered spec; the partials are then the source of truth |
| Hierarchy | Records, fields, subfields, and information items | Spec, sections, blocks, and inline content |
| Shared definitions | Pattern library, reusable `$defs` | Cross-reference table, bibliography, and reusable `$defs` |
| Logic | Condition and constraint AST | The same AST shape, used for the applicability of normative requirements |
| Combine | Merge partial JSON files | `mrs combine` |
| Validate | JSON Schema with friendly paths | `mrs validate` |
| Transform | JSON to HTML, isolated from the prose | `mrs render`, which reads only the combined MRS |
| Post-process | Hyperlinks, clean-up | `mrs postprocess`: back-reference ids, anchor checks |
| Verify | Side-by-side human review | `mrs verify`: canonical DOM diff with text, link, and structure scores |
| Workflow | Batch script | `mrs build`, which runs every stage and prints a report |

## Design choices

- Python, as NIST chose, with `jsonschema`, `beautifulsoup4`, and `lxml`.
- Generated or derivable markup is not stored. Section numbers, the table of contents,
  self-links, back-reference ids (`ref-for-…`), section-reference link text, and the
  index are rebuilt from data, the way NIST's transform adds hyperlinks.
- Normative requirements (RFC 2119 keywords outside notes and examples) are lifted into
  a requirements table, each with an `appliesWhen` predicate in NIST's AST shape where
  the prose states one (for example, "In quirks mode and limited-quirks mode").
- Content the model does not understand yet is kept as a typed `html` fallback block
  and counted in the report, so coverage is measured instead of assumed.

## Milestones

1. Quirks Mode Standard (smallest WHATWG spec) end to end, verified at full fidelity.
2. A second, larger WHATWG spec to stress the model (IDL blocks, tables, algorithms).
3. Requirements view: an HTML page per spec that lists every requirement with its
   level and condition, the analogue of NIST's Fig. 5.
