# nist-mrs

Independent implementation of the Machine-Readable Specification (MRS) framework
described in NIST IR 8616. https://doi.org/10.6028/NIST.IR.8616

It provides the paper's build process: a JSON schema, a validator, and a
transformation that renders a valid MRS as human-readable HTML.
[docs/PAPER-COVERAGE.md](docs/PAPER-COVERAGE.md) maps each part of the paper to
the code and lists everything added beyond it.

## Usage

```sh
pip install -r requirements.txt
./build.sh examples/appendix-b
```

This writes `build/appendix-b.json` and `build/appendix-b.html`. Like the batch
script in the paper, `build.sh` runs four steps, and each one also runs on its own:

| Step | Command |
|---|---|
| 1. Merge the partial JSON files | `python3 -m mrs.combine -i <split-dir> -o <mrs.json>` |
| 2. Validate against the schema | `python3 -m mrs.validate <mrs.json>` |
| 3. Transform to HTML | `python3 -m mrs.transform <mrs.json> -o <mrs.html>` |
| 4. Clean up the HTML | `python3 -m mrs.postprocess <mrs.html>` |

## Split directory layout

```
<split-dir>/
  metadata.json           {"metadata": {...}, "encodings": [...]}
  patterns.json           optional pattern library: {"name": {"regex": "..."}}
  evaluator_catalog.json  optional list of evaluator functions
  tables/*.json           optional external tables, one per file
  record_types/*.json     one record type per file
```

## Validation

The validator checks that the merged document is valid JSON and conforms to
`schema/mrs.schema.json`. When it does not, it reports the most relevant error
with a friendly path built from the data, for example
`recordTypes[Type-8 Signature Image Record].fields[8.006 HLL].constraints`.

It then checks that every `call` expression agrees with the `evaluatorCatalog`
entry of the same name (argument count, argument types, return type,
cardinality, and missing-value behavior), and that every encoding, pattern, and
table the document refers to is defined.

## Evaluator catalog

A requirement that the expression language cannot state is a `call` to a named
function. The function's catalog entry is its external contract: its arguments,
return type, missing-value behavior, and a description of what an evaluator must
compute. Functions are deterministic and side-effect free.

```json
{
  "name": "number.isEven",
  "description": "True when the integer is divisible by two.",
  "args": [{"name": "value", "type": "integer"}],
  "returnType": "boolean",
  "deterministic": true
}
```
