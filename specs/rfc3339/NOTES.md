# RFC 3339 capture: notes

An exploratory capture of RFC 3339 (Date and Time on the Internet: Timestamps),
as updated by RFC 9557 (Timestamps with Additional Information), in the MRS
format on `main`. The engine, schema, and renderer were not changed. Where the
format could not say something, this file records it instead.

Build it with:

```sh
./build.sh specs/rfc3339
```

It validates and renders to `build/rfc3339.html`.

## What is captured

One record type, **Type-1 Internet Date/Time**, with two encodings:

| Encoding | Wire form |
|---|---|
| `rfc3339` | `date-time` of RFC 3339 Section 5.6 |
| `ixdtf` | `date-time-ext` of RFC 9557 Section 4.1: the same `date-time` plus an optional suffix |

| Field | Mnemonic | Content |
|---|---|---|
| 1.001 | YEAR | 0 to 9999 |
| 1.002 | MON | 1 to 12 |
| 1.003 | MDAY | 1 to 28, 29, 30, or 31 by month and leap year |
| 1.004 | HOUR | 0 to 23 |
| 1.005 | MIN | 0 to 59 |
| 1.006 | SEC | 0 to 58, 59, or 60 by leap second |
| 1.007 | SFRC | Optional fraction of a second, as a digit string |
| 1.008 | TOFF | Time offset: LOFK (local offset known) and LOFM (offset in minutes) |
| 1.009 | TZON | IXDTF only: time zone name or offset time zone, with critical flag |
| 1.010 | SFXT | IXDTF only: repeating suffix tags (critical flag, key, value) |

Supporting data: six patterns (the full grammars plus component rules), four
evaluator functions, and one table (the initial IANA suffix key registry).

## Tally

Every normative or behavior-shaping statement in the two RFCs, by where it
ended up.

- **Native**: checked by the schema's own constructs (ranges, conditionals,
  expressions, occurrence, patterns on logical values).
- **Native, idiom**: native, but only through the assertion idiom or an
  undeclared context variable (see Gaps 5 and 7).
- **Evaluator**: a `call` to an `evaluatorCatalog` contract.
- **Unbound**: the data is in the document, but nothing applies it.
- **Prose**: only in a description or notes, so a human reads it but nothing
  checks it.
- **Not captured**: the format has no place for it.

| # | Source | Requirement | Where it went |
|---|---|---|---|
| 1 | 3339 §1 | Years 0000 to 9999 | Native |
| 2 | 3339 §3 | MUST generate four-digit years | Native (wire length 4) |
| 3 | 3339 §3 | Two-digit years deprecated; accept only when harmless; handle 3-digit and non-numeric years | Not captured |
| 4 | 3339 §3, §4.4 | Dates and times MUST be fully qualified | Native (TOFF Mandatory) |
| 5 | 3339 §4.2 | Offset means local time minus UTC | Prose |
| 6 | 3339 §4.2 | Offsets are whole minutes | Native (integer minutes) |
| 7 | 3339 §4.3 + 9557 §2 | Z and -00:00 mean UTC known, local offset unknown; +00:00 means UTC preferred | Native (logical model) + Prose (decoding) |
| 8 | 3339 §4.4 | Systems with unqualified local time MUST synchronize (NTP, gateway, user prompt) | Not captured |
| 9 | 3339 §5.1 | Same-format timestamps sort as strings | Prose |
| 10 | 3339 §5.2 | Clients SHOULD transform for local display | Not captured |
| 11 | 3339 §5.4 | No day of week | Prose (absent by design) |
| 12 | 3339 §5.6 | This profile SHOULD be used in new protocols | Prose |
| 13 | 3339 §5.6 | `date-time` grammar: order, separators, digit counts | Unbound (pattern) + Native (per-field syntax) |
| 14 | 3339 §5.6 | `T` and `Z` may be lower case | Unbound (pattern) + Native (format list) |
| 15 | 3339 §5.6 | Generators SHOULD use upper case | Prose |
| 16 | 3339 §5.6 | Case-sensitive contexts MAY require upper case | Not captured |
| 17 | 3339 §5.6 | Applications may use a space instead of `T` | Prose |
| 18 | 3339 §5.6 | Fraction is one or more digits, unlimited | Native |
| 19 | 3339 §5.7 | Month 01 to 12 | Native |
| 20 | 3339 §5.7 | Day maximum by month | Native |
| 21 | 3339 §5.7, App. C | Leap-year rule for February | Native (modulo arithmetic) |
| 22 | 3339 §5.7 | Hour 00 to 23, not 24 | Native |
| 23 | 3339 §5.6 | Minute 00 to 59; offset hour and minute ranges | Native |
| 24 | 3339 §5.7 | Second 60 only at an inserted leap second, max 58 at a removed one, shifted by the offset | Evaluator (`rfc3339.leapSecondAt`) |
| 25 | 3339 §5.7 | Do not generate a leap second before it is announced | Prose |
| 26 | 9557 §2.3 | Use Z rather than -00:00 | Prose |
| 27 | 9557 §1.2 | Offset time zones strongly discouraged; MUST NOT copy the offset into one | Prose |
| 28 | 9557 §3.1 | Tags are key=value; values are hyphen-joined items | Native (patterns) |
| 29 | 9557 §3.1 | Keys lower case; values case-sensitive | Native (key pattern) + Prose (value comparison) |
| 30 | 9557 §3.2 | Underscore keys MUST NOT be interchanged and MUST be rejected unless configured | Native, idiom (`profile` variable) |
| 31 | 9557 §3.3 | Suffix tags are optional to generate | Native |
| 32 | 9557 §3.3 | Elective tags may be ignored | Native, idiom |
| 33 | 9557 §3.3 | Critical unrecognized key MUST be treated as erroneous | Native, idiom (`context` variable) |
| 34 | 9557 §3.3 | Applications MAY process inconsistent elective tags | Not captured |
| 35 | 9557 §3.3 | Duplicate elective keys: MUST use the first | Not captured |
| 36 | 9557 §3.3 | Conflicting duplicates with a critical one are erroneous | Not captured |
| 37 | 9557 §3.4 | Critical time zone inconsistent with offset: MUST act; elective: MAY | Evaluator (`ixdtf.zoneOffsetAt`) + Native, idiom |
| 38 | 9557 §3.4 | Z with a time zone is never inconsistent | Native |
| 39 | 9557 §1.2 | Offset time zone must repeat the timestamp's offset | Native, idiom |
| 40 | 9557 §4.1 | `date-time-ext` grammar | Unbound (pattern) + Native (per-field syntax) |
| 41 | 9557 §4.1 | Time zone name grammar, excluding `.` and `..` | Native (pattern) |
| 42 | 9557 §4.1 | Unknown time zone names are treated as inconsistencies | Evaluator (`ixdtf.isKnownZone`) |
| 43 | 9557 §5 | `u-ca` value is a Unicode Calendar Identifier | Evaluator (`cldr.isCalendarIdentifier`) |
| 44 | 9557 §6 | Initial suffix key registry | Unbound (table) |
| 45 | 9557 §7 | Security considerations (disclosure, inconsistent data) | Not captured |

Counting each row once by its strongest machine-checked part:

| Where it went | Rows |
|---|---|
| Native | 19 |
| Native, idiom | 4 |
| Evaluator | 4 |
| Unbound | 1 (#44); #13, #14, and #40 are also partly unbound |
| Prose | 9 |
| Not captured | 8 |

So about half the statements are machine-checked without any external
contract, and almost all of the value-range and structure rules are. What
falls out is mostly of three kinds: rules about who must do something
(generator, recipient, system), rules about processing rather than data, and
anything needing an external, changing dataset.

## Judgment calls

1. **One record type, two encodings.** IXDTF is an RFC 3339 `date-time` plus a
   suffix, so I modeled one logical timestamp with an `rfc3339` and an `ixdtf`
   encoding, rather than two record types. Fields 1.009 and 1.010 have an
   occurrence of 0 under `rfc3339`, using a reference with `scope: encoding`.
   The alternative, a second record type, needs a way to embed Type-1 in it,
   which the format lacks (Gap 9).
2. **Fields are grammar components.** Each `date-time` component is a field,
   numbered 1.001 onward in the ANSI/NIST style. The numbers mean nothing in the
   RFC. `full-date`, `partial-time`, and `full-time` have no node of their own.
3. **The offset is semantic, not syntactic.** TOFF holds LOFK (is the local
   offset known) and LOFM (local minus UTC, in minutes), not sign, hours, and
   minutes. This makes the RFC 9557 change fall out naturally: `Z`, `z`, and
   `-00:00` all decode to LOFK false, and `+00:00` decodes to LOFK true with
   LOFM 0. The logical view does not keep which of `Z`, `z`, or `-00:00` was
   written; only the wire does.
4. **The fraction stays a digit string.** `.5` and `.50` are the same number, but
   the RFC's sorting property (§5.1) depends on the digit count, and trailing
   zeros can carry precision. Keeping the digits is lossless; a decimal is not.
5. **Leap seconds are an evaluator contract.** The rule needs the UTC date and
   time, which means subtracting the offset with day and month rollover, and then
   a lookup in the IERS leap second list. The rollover could be written natively
   with `math`, but only clumsily, and the list is external anyway. The function
   returns `inserted`, `removed`, or `none`, and SEC's conditional picks 60, 58,
   or 59. I did not embed RFC 3339 Appendix D as a table: it stops in 1998 and
   the RFC defers to the IERS.
6. **The assertion idiom.** The format cannot say "this combination is an error"
   directly. A `conditionalValue` with one case whose `when` is the acceptable
   condition, plus `onNoMatch: error`, says exactly that: anything else is an
   error. I used it for the critical-flag rules, the experimental keys, and the
   offset time zone check. It reads well in the HTML (`IF ... THEN ... ELSE
   error`), but it puts the rule in the predicate and leaves the result nearly
   empty.
7. **Recipient rules became validity rules.** "A recipient MUST treat a critical,
   unrecognized tag as erroneous" is about what a recipient does. I encoded it
   as "the data is in error for this recipient", using a `context` variable for
   the keys the recipient recognizes. This mixes data validity with recipient
   behavior, and the result depends on who evaluates it.
8. **Z with an offset time zone counts as consistent.** RFC 9557 says this only
   for named time zones (§3.4). I applied the same reasoning to offset time
   zones, since Z asserts no local offset. The RFC does not say so.
9. **Suffix values are kept joined.** The grammar splits `islamic-civil` into two
   `suffix-value` items, but the calendar identifier is the whole string. SXVL
   holds the joined value.
10. **Excluded on purpose:** the space separator and two-digit years. Both sit
    outside the `date-time` grammar, as readability and legacy leniency.
11. **Wording is paraphrased.** Descriptions restate each rule and cite its
    section. They are not quotes.
12. **Source texts.** This environment cannot reach rfc-editor.org. RFC 9557 was
    taken from the working group's source (`ietf-wg-sedate/draft-ietf-sedate-datetime-extended`
    on GitHub, `main`), and section numbers were mapped from its outline. RFC 3339
    came from a fetched copy read through a summarizer, cross-checked against
    what I know of the text. Both are worth a pass against the published RFCs.
13. **Authoring.** The record type is 2,000 lines of JSON with 51 reference
    objects. I wrote it with a throwaway script that generates the JSON, so
    repeated references stay identical. Only the JSON is committed.

## Gaps in the format

These are things the schema on `main` cannot express. None of them were fixed.

1. **No home for a whole-string grammar.** A pattern can only constrain a
   logical value (`valueConstraint.patternRef`). `syntax` has no `patternRef`
   and a record type has no `constraints`. So the full `date-time` and
   `date-time-ext` grammars sit in the pattern library, and the record's
   `syntax.notes` names them in prose.
2. **No mapping between wire and logical values.** A representation says what
   the wire looks like, but not how it decodes. "`-00:00` decodes to LOFK false"
   is prose. Fig. 8 has the same limit, but there the mapping is trivial.
3. **No layout for text encodings.** There is no way to say that the fields
   appear in this order with `-`, `T`, and `:` between them. `paths` covers XML
   only.
4. **No roles and no requirement levels.** Nothing distinguishes a generator from
   a recipient, or MUST from SHOULD from MAY. `condition` (Mandatory, Optional,
   User-defined) is about presence. About a third of the statements in the tally
   are role-specific or SHOULD-level.
5. **No first-class assertion.** See judgment call 6. Results of a conditional
   are literal-only, so "TZOF equals the timestamp's LOFM" cannot be a value
   constraint and has to move into the predicate.
6. **One value constraint per element.** `constraints` takes either `value` or
   `conditionalValue`, so the experimental key rule and the critical key rule,
   which are independent, had to be merged into one predicate.
7. **Context variables are undeclared.** `encodingId`, `experimentalSuffixKeys`,
   and `recognizedSuffixKeys` are names an evaluator has to know about. Nothing
   declares their type or meaning, much like `RECORD_TYPES` in the paper.
8. **Encodings cannot share representations.** Fields 1.001 to 1.008 carry
   identical `rfc3339` and `ixdtf` syntax, because one encoding cannot say it
   extends another. The rendered page shows each twice.
9. **No composition.** Other protocols use `full-date` or `full-time` alone.
   There is no reusable group of fields and no way to embed a record type in
   another. A `featureSet` groups fields but cannot be referenced.
10. **No derived values.** The meaning of a timestamp is an instant (local time
    minus offset), but the format cannot define a computed value. A reference can
    ask for `value: computed`, but nothing says how it is computed. So the leap
    second check passes six raw components to an evaluator.
11. **External, changing data.** The IERS leap second list, the Time Zone
    Database, CLDR calendars, and the IANA suffix key registry all change over
    time. A `table` is a snapshot, and `tableRef` checks membership, which is
    not the rule here (recognition depends on the recipient). The evaluator
    contracts say "the recipient's copy of the database", which makes them
    deterministic only for a given database version, while the schema requires
    `deterministic: true`.
12. **Regexes in expressions are inline.** `matches` takes a literal regex, not a
    pattern library reference, so the same rule can live in two places.
13. **No traceability field.** Section numbers are only in descriptions.

What worked well: numeric ranges; month and leap-year conditionals written
entirely natively, including the leap-year arithmetic with `modulo`; occurrence
that depends on another item (LOFM present only when LOFK is true) or on the
encoding; `in` against a literal list; `defaultWhenMissing` (LOFM counts as 0
under Z); and the validator catching argument mismatches against the catalog.

## Open questions

1. Should MRS carry roles (generator and recipient) and requirement levels, or
   should it stay a model of valid data, with everything else left as prose?
2. Is the assertion idiom acceptable, or does the format need an explicit
   assertion?
3. Where should a whole-string grammar attach: `syntax.patternRef`, record-level
   constraints, or an evaluator call?
4. Should decoding be an evaluator contract per encoding (decode and encode
   functions), or a declarative mapping?
5. Should the logical view keep whether `Z`, `z`, or `-00:00` was written?
6. How should external, versioned datasets be modeled: tables, evaluators, or a
   declared external source with a pinned version?
7. Should RFC 3339 and RFC 9557 be separate documents, so that each rule traces
   to one source, with some way to say one updates the other?
8. Is a generator script acceptable as the authoring tool for verbose documents,
   or should authoring stay hand-written JSON?
9. What next: HTML's dates and times microsyntaxes (§2.3.5) cover the same
   domain as parsing algorithms, and would show how much of this tally changes
   when rules are written as steps instead of a grammar.
