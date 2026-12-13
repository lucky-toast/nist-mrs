# The requirements model

The point of a machine-readable specification, in NIST IR 8616 and here, is to capture what a
standard **requires** as data that software can use. Rebuilding the published page is not
the goal. The first version of this project matched the page markup exactly, which shows
that extraction loses nothing. It says little about requirements, though, because most of
the document passed through as text and attributes. This model is the actual MRS.

## What it holds

| Part | NIST IR 8616 counterpart | Holds |
|---|---|---|
| Definitions | Data elements (id, mnemonic, name, description) | Every term the spec defines: id, linking texts, kind, what it is `for`, section, defining sentence |
| Algorithms | Condition and constraint logic | Name, owner, parameters, and an ordered tree of steps; state machines keep one case per state |
| Steps | Logic predicates and outcomes | Kind (`let`, `set`, `if`, `otherwise`, `return`, `assert`, `forEach`, `while`, `append`, `increase`, `goto`, `throw`, `validationError`, `compound`, …), variable, value, condition, terms referenced, sub-steps |
| Conformance statements | Condition and occurrence rules | RFC 2119 level, statement, and an `appliesWhen` predicate where one can be derived |
| Web IDL | Encoding representations | Each IDL block, as source text |

Conditions use the expression tree from NIST IR 8616 Appendix A.2 (`comparison`, `logical`,
`ref`, `literal`). WHATWG prose needs a few more shapes: `term` (a linked definition),
`member` (url’s host), `call` (the result of running an algorithm with arguments),
`construct` (a new URL), `list` (alternatives such as U+002F (/) or U+005C (\)), and
`predicate` (url includes credentials). One more kind, `prose`, holds wording the grammar
could not formalize. It keeps the sentence and the terms it references, and it is counted, so the
share of conditions that are truly machine-readable is measured instead of assumed.

## How it is checked

The review page (`requirements.html`) is generated from the model alone. Verification then
reads the original spec with simpler, independent rules and checks two things.

1. **Coverage.** Every definition, algorithm step, and IDL
   block in the original has a counterpart in the model. Anything missing is listed.
2. **Formalization.** For each step whose meaning the model captured as structure (kind,
   variable, value, condition), prose is generated back from that structure and compared
   with the original sentence. Matching sentences show the structure holds the meaning,
   which is the same evidence NIST's regenerated field descriptions give. Steps kept only
   as prose are counted separately and reported as not yet formalized.

The exact markup round-trip (`docs/VERIFICATION.md`) is kept only as a check that
extraction is lossless. It is not a measure of the MRS.

Steps chained in one sentence ("set buffer to the empty string and state to path start
state") become a `compound` step whose parts are each formal steps. The model's shape is
fixed by [`requirements.schema.json`](../src/mrs/schema/requirements.schema.json), and
`mrs build` rejects a model that does not satisfy it.
