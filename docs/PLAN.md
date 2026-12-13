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

## What this repository does

The same process, applied to WHATWG standards.

```
original spec ──(authoring: a person or an LLM)──▶ MRS partials ──combine──▶ MRS
MRS ──validate──▶ trace quotes to the spec ──▶ completeness report ──render──▶ review page
```

| Stage | NIST IR 8616 | Here |
|---|---|---|
| Author | Experts write the JSON from the standard | A person or an LLM writes requirement records per section, helped by `mrs index` |
| Hierarchy | Records, fields, subfields, and information items | Concepts (structures and their fields, algorithms, interfaces) and requirement records |
| Logic | Condition and constraint AST | The same AST shape for conditions and effect values |
| Combine | Merge partial JSON files | `mrs combine` |
| Validate | JSON Schema with friendly paths | `mrs validate`: schema, ids, and references |
| Trace | Not described | Every quote must appear in its section of the spec, and every anchor must exist |
| Completeness | Manual review | `mrs check`: every RFC 2119 statement, algorithm step, and Web IDL definition must be captured |
| Transform | JSON to HTML, isolated from the prose | `mrs render`: requirements on the left, the cited spec text on the right |
| Review | People compare the generated HTML with the standard | [REVIEW-CHECKLIST.md](REVIEW-CHECKLIST.md): model reviewers from another family, then human sign-off, then a retrospective that updates the versioned checklist |
| Workflow | Batch script | `mrs build` |

## Design choices

- Spec to MRS is not automated. The prose is not parsed by a grammar; the author records
  what each passage requires, in data, and quotes the passage it came from.
- Records are about meaning: subject, conformance class, obligation level, condition, and
  effects. The quote is the only place the spec's wording appears.
- Algorithm steps are requirements too. WHATWG requires implementations to produce the
  same results as its algorithms, so each step's outcome is a MUST with `levelBasis`
  `algorithm`.
- Completeness is measured against units found in the original spec independently of the
  MRS, so a missing requirement shows up as a named gap.
