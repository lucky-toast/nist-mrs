# Project specification

This document states what nist-mrs is meant to be. The implementation is reviewed against it.
Where the current code falls short, the gap is listed under [Known gaps](#known-gaps).

## Purpose

nist-mrs replicates the machine-readable specification (MRS) process described in NIST IR 8616
for WHATWG standards. Quirks Mode and URL are the pilot specs.

## The MRS

The MRS is the single source of truth for a spec's requirements.

- **Requirements-based.** It captures what the spec requires: conditions, obligation levels,
  effects, algorithm logic, data structures, and Web IDL. It records meaning, independent of
  how the prose is worded.
- **Lossless.** Every requirement in the spec is in the MRS, and nothing in the MRS goes
  beyond the spec. Each requirement cites the spec text it comes from.
- **Neutral.** The MRS is shaped by the spec, not by any use of it. It carries no fields,
  shortcuts, or omissions that serve one consumer over another.
- **Structured and validated.** It follows a JSON Schema, with conditions and values in the
  abstract syntax tree shape of NIST IR 8616 Appendix A.2, kept as modular partial files.

## Authoring

Turning a spec into its MRS is an authoring step done by an LLM or a person, as NIST's experts
did. It is not done by parsing the prose with an algorithm. Tooling supports authors with a
worklist of the spec's normative units and with the checks below.

## Rendering

A human-readable HTML view is generated from the structured MRS. It presents the requirements
from the data, not passthrough prose, so a reviewer can compare it with the spec. A match
means the same requirements, not the same words. The view places each requirement beside the
spec text it cites, and flags spec content no requirement captures.

## Validation

1. **Automated checks.** Every build verifies:
   - the MRS satisfies its schema;
   - ids are unique and references resolve;
   - every quote appears in the section it cites and every anchor exists (traceability);
   - every normative unit found in the spec is captured (coverage).
2. **Model review.** One or more frontier models from a different family than the author
   review the MRS.
3. **Fixes.** The author resolves every finding, or records why it stands.
4. **Human sign-off.** A person gives final sign-off.
5. **Retrospective.** Gaps found in review that the checklist did not ask about are added to
   the checklist, and its version is raised.

Steps 2 to 4 use the versioned [review checklist](REVIEW-CHECKLIST.md), and each sign-off
records the checklist version used.

## Scope

The repository owns encoding specs into the MRS, rendering it, and reviewing it. Anything that
consumes the MRS is out of scope and is not described here.

## Known gaps

The current implementation differs from this specification in these ways.

- **Coverage counts only some units.** The coverage check counts RFC 2119 statements,
  algorithm steps, and Web IDL definitions. Requirements stated without a keyword, such as
  constraining definitions, are captured where authors saw them but are not counted.
  Definitions are not checked against concepts.
- **Helper predicates are undefined.** Condition trees use helper predicates named after spec
  terms, such as `isASCIIAlpha`, that the MRS does not define as concepts. Terms from other
  specs are not modeled.
- **Step order is implicit.** Algorithm step order follows record order and optional step
  numbers, not an explicit field the schema enforces.
- **Plain-language summaries are authored.** The view renders authored summaries next to the
  structured fields. The structured fields are generated into the view, but the summaries are
  text written by the author.
- **Review has not happened yet.** Neither pilot spec has had a model review or human
  sign-off, and the tooling does not record review results; the checklist is filled in by
  hand.
- **Spec indexing is Bikeshed-only.** The source indexer reads Bikeshed output only.
