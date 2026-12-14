# Coverage of NIST IR 8616

This file maps each part of the paper to where it lives in this repository, and
lists everything this repository adds that the paper does not print.

## Appendix A

Every definition in Fig. 6 and Fig. 7 is copied verbatim into the `$defs` of
`schema/mrs.schema.json`, including the two mixins that no other definition
references.

| Appendix A item | Figure | Where |
|---|---|---|
| `recordType` | 6 | `$defs/recordType` |
| `dataElement` (mixin) | 6 | `$defs/dataElement` |
| `field` | 6 | `$defs/field` |
| `limitedDataField` | 6 | `$defs/limitedDataField` |
| `subfieldSet` | 6 | `$defs/subfieldSet` |
| `subfieldStructure` | 6 | `$defs/subfieldStructure` |
| `subfieldPresenceAssertion` | 6 | `$defs/subfieldPresenceAssertion` |
| `informationItem` | 6 | `$defs/informationItem` |
| `informationItemEntry` | 6 | `$defs/informationItemEntry` |
| `informationItemSet` | 6 | `$defs/informationItemSet` |
| `featureSet` | 6 | `$defs/featureSet` |
| `identifiable` (mixin) | 6 | `$defs/identifiable` |
| `expression` | 7 | `$defs/expression` |
| `predicate` | 7 | `$defs/predicate` |
| `literalExpression` | 7 | `$defs/literalExpression` |
| `referenceExpression` | 7 | `$defs/referenceExpression` |
| `callExpression` | 7 | `$defs/callExpression` |
| `comparisonExpression` | 7 | `$defs/comparisonExpression` |
| `logicalExpression` | 7 | `$defs/logicalExpression` |
| `mathExpression` | 7 | `$defs/mathExpression` |
| `numericExpression` | 7 | `$defs/numericExpression` |
| `booleanExpression` | 7 | `$defs/booleanExpression` |

One line break in Fig. 7 falls after a hyphen: `referenceExpression` reads
"value-" then "view semantics". The schema joins it as "value-view", since the
PDF cannot show whether a space followed the hyphen.

The `callExpression` rules for the paper's own functions (`presence.present`,
`date.isPartialDate`, `media.isImage`, and the rest) are kept as printed. They
constrain a call only when it uses one of those names.

## Sections 2 to 5

| Paper | Where |
|---|---|
| Records, fields, subfields, and information items (Table 1) | Appendix A definitions |
| Shared pattern library of regular expressions (Section 2) | `patterns` in the document, `patternRef` in value constraints |
| Conditional value constraints (Fig. 2) | `$defs/conditional`, `$defs/constraints` |
| Condition and occurrence logic (Section 2) | `$defs/conditionType`, `$defs/occurrenceType` |
| Evaluator catalog that calls must agree with (Fig. 7, `callExpression`) | `evaluatorCatalog`, checked by `mrs/validate.py` |
| Modular partial JSON files (Section 3, Fig. 3) | split directory layout, merged by `mrs/combine.py` |
| Batch script with four steps (Section 3, Fig. 3) | `build.sh` |
| Validation against the schema with a friendly path to the most relevant error (Section 3) | `mrs/validate.py` |
| HTML generated only from the JSON (Sections 3 and 4, Fig. 4 and Fig. 5) | `mrs/transform.py` |
| Hyperlinks for record types, field numbers, information items, and tables (Section 3) | `mrs/transform.py` |
| Post-processing cleanup of the HTML (Section 3) | `mrs/postprocess.py` |
| Field 8.006 example (Appendix B, Fig. 8) | `examples/appendix-b`, unchanged |

## What this repository adds

The paper references these definitions but does not print them. Each one is the
smallest shape that fits the paper's examples, and each carries a `$comment`
starting "Not printed in NIST IR 8616" in the schema.

| Definition | Based on |
|---|---|
| Document root (`metadata`, `encodings`, `patterns`, `tables`, `evaluatorCatalog`, `recordTypes`) | Fig. 3 and Fig. 4 |
| `metadata` (title, version, date, website, description) | Fig. 4 header |
| `encoding`, `encodingId` | Fig. 4 encodings row, Fig. 5 headings, Fig. 8 keys |
| `encodingRepresentations`, `representation`, `syntax` | Fig. 8 |
| `countRange` (fixed, or min and optional max) | occurrence and length in Fig. 8 |
| `occurrenceType`, `occurrenceValue`, `dynamicOccurrence` | Section 2, `dynamicFixed` in Fig. 6 |
| `conditionType`, `conditionValue` (Mandatory, Optional, User-defined) | Section 2, Fig. 8 |
| `conditional` | Fig. 2 and Fig. 8 |
| `constraints`, `valueConstraint` | Fig. 2, Fig. 8, and the Value Constraints bullet in Section 2 |
| `pattern` | Section 2 pattern library |
| `table` | "references to external tables" in Section 2, table hyperlinks in Section 3 |
| `evaluatorFunction` | the `evaluatorCatalog` named by `callExpression` |
| `idType`, `functionName`, `literal`, `dataType`, `cardinality`, `missingBehavior`, `zeroBasedPosition`, `figure` | values used in Fig. 6 to Fig. 8 |

Choices where the paper allows more than one reading:

- `constraints.value` holds an unconditional value constraint. The paper only
  shows `conditionalValue`.
- `conditional.resultType` also accepts `condition` and `occurrence`, so the same
  structure serves the condition and occurrence logic of Section 2. Only
  `firstMatch` and `onNoMatch: error` are allowed, because those are the only
  values shown.
- `cardinality` adds `many`; `missingBehavior` adds `true`. The paper shows only
  `one`, `false`, and `error`.
- Condition types use the casing of Fig. 8 (`Mandatory`), so the others are
  `Optional` and `User-defined`.
- An evaluator catalog entry may set `variadic`, because `presence.present`
  takes one or more arguments.
- The validator also checks, beyond the schema, that encodings, patterns,
  tables, and functions referenced in the document are defined and that
  regular expressions compile.
- Identifiers are unique across the whole document. The paper says an
  identifier is unique and is "typically a record type number, a combination
  of a record type number and field number", so field identifiers are checked
  across all record types and feature sets, not per record. A `startId` and
  `endId` range claims every identifier between them, so a field inside a
  range, or two overlapping ranges, is a duplicate. Ranges compare numerically
  part by part (`8.200` to `8.900`); identifiers that are not dot-separated
  numbers are only compared for equality.
- A reference whose `value` is `encoded` or `wire` must name its `encodingId`.
  Fig. 7 requires it "when the encoding is not otherwise implied", and nothing
  else in the document implies one.

## Not implemented

- Transactions. The paper mentions them but Table 1 starts at records.
- Implementation profiles. Section 3 says the modular files support them but
  does not describe them.
- Resolving references such as `8.004:SRT` to a field that exists. The paper
  does not say whether the build checks this, and Appendix B refers to a field
  it does not print.
