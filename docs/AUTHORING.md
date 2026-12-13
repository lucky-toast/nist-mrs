# Authoring requirement records

Turning a spec into its MRS is an authoring step, done by a person or an LLM, the way NIST
experts wrote the ANSI/NIST-ITL MRS by hand. No parser turns prose into requirements. The
tooling helps the author with a worklist, checks what was written, and shows what is still
missing.

## Layout

```
specs/<name>/source/<name>.html     the original spec, rendered at a pinned commit
specs/<name>/mrs/spec.json          spec metadata and conformance classes
specs/<name>/mrs/sections/*.json    one file per spec section: {section, concepts, requirements}
```

`section` is the id of the spec heading the records come from. Every quote in that file must
appear in that section's own text (the text between its heading and the next heading).

## Workflow

1. `uv run mrs index specs/<name> --section <id> --text` prints the section's text and the
   normative units found in it: RFC 2119 statements, algorithm steps, and Web IDL definitions.
2. Write the section file.
3. `uv run mrs validate specs/<name>` checks the schema, ids, references, anchors, and quotes.
4. `uv run mrs check specs/<name> --missing` lists units no record captures yet.
5. `uv run mrs build specs/<name>` writes `build/<name>/review.html` for a side-by-side check.
6. Review, fix, sign off, and hold a retrospective, as set out in
   [REVIEW-CHECKLIST.md](REVIEW-CHECKLIST.md).

## Concepts

A concept is something requirements are about: a data structure, a type or value set, an
algorithm, a state machine, an interface, a string format, a behavior, or a term.

- `id` is the slug of the spec anchor that defines it: lowercase, and every run of characters
  other than `a-z`, `0-9`, `.` and `-` becomes `-`. `#concept-url-parser` becomes
  `concept-url-parser`, and `#dom-url-href` becomes `dom-url-href`. Because ids come from
  anchors, a record can refer to a concept defined in another section file. A concept with no anchor of its own, such as an
  algorithm written inline, uses its section's anchor plus a descriptive suffix.
- `anchor` is that element id in the spec.
- Structures list `fields` (name, type, nullable, default). Algorithms list `inputs` and an
  `output`. Interfaces list `members`, each with the anchor of its definition. Value sets list
  `values`.

## Requirements

A requirement record says, in data, what a conforming implementation must do.

| Field | Meaning |
|---|---|
| `id` | Stable, readable id, such as `basic-url-parser.scheme-start.alpha` |
| `subject` | The concept the requirement constrains, usually the algorithm the step belongs to |
| `conformanceClass` | Who must conform, from `spec.json` |
| `level` | `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, or `MAY` |
| `levelBasis` | `keyword` when the text uses an RFC 2119 word; `algorithm` when it is an algorithm step, which WHATWG requires implementations to follow with the same result |
| `condition` | When it applies: a plain `summary`, and where the condition is a clear predicate, an `expression` tree in the shape of NIST IR 8616 Appendix A.2 |
| `effects` | What happens: `returns`, `fails`, `throws`, `sets`, `appends`, `reports-validation-error`, `transitions`, `constrains`, `performs`, or `renders`, each with a summary and, where useful, `target`, `value`, or `error` |
| `sources` | One or more verbatim quotes from the section, each with the nearest `anchor` and the step number where there is one |

Write summaries in plain words about meaning. They do not have to follow the spec's wording;
the quote keeps the wording. Keep one requirement per independently testable outcome: an
`If … then …` step is one record, and a step that does two unrelated things can be two.
Steps that only declare a variable can be merged into the record that uses it, as long as
each step is quoted by some record.

### Expressions

`ref` paths name variables and fields (`url.scheme`, `c`, `state`). `literal` carries a value
and a `valueType` (`string`, `codePoint`, `byte`, `integer`, `boolean`, `null`, `failure`,
`list`, `state`). `comparison` uses `eq`, `ne`, `lt`, `lte`, `gt`, `gte`, `in`, `notIn`,
`isA`, `startsWith`, `contains`, `isNull`, `notNull`, `isEmpty`, or `notEmpty`. `logical` is
`and`, `or`, or `not`. `call` names a spec algorithm or predicate. `math` covers arithmetic.

## Completeness

A unit counts as captured when a record in the same section quotes all of it, or quotes at
least 60% of it. A step whose exact text appears several times in a section needs as many
quotes. Web IDL definitions count as captured when an interface concept lists them as members.
