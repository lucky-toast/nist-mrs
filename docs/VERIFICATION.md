# Verification

NIST IR 8616 verifies its MRS by rendering HTML from the JSON alone and reviewing it beside
the original. `mrs verify` makes that comparison mechanical.

## What is compared

Both documents are parsed with an HTML5 parser (`html5lib`), and each `<body>` is flattened
into canonical lines: one line per element with its sorted attributes, and one line per
non-empty text node. Four scores come out of that:

| Score | Compares |
|---|---|
| Structure | Canonical lines, in order |
| Text | Word tokens, in order |
| Links | Every `(href, link text)` pair, as a multiset |
| Anchors | Every element `id`, as a multiset |

"Exact match" means the canonical diff is empty.

## What is normalized away

- Runs of whitespace collapse to one space, and whitespace-only text is dropped. The spec's
  markup wraps lines freely, so this carries no meaning.
- `<script>`, `<style>`, and `<template>` are skipped. They hold Bikeshed's interactive
  definition panels, which are behaviour rather than specification content.
- Eight-character hexadecimal ids are skipped. Bikeshed derives them from an internal hash to
  wire the index to those panels.
- `<head>` is not compared. It holds stylesheet links and generator metadata.

## Isolation

The renderer receives only the combined MRS document. It never sees the source HTML, so
anything that appears in the regenerated page came from the JSON. Markup that the extractor
could not model is kept as an `html` fallback block. The build prints how many fallbacks it
rendered, so a perfect score built on fallbacks would be visible.

## Where extraction reads Bikeshed internals

The cross-reference table (which spec defines each external term) comes from the
`refsData` and `dfnPanelData` script blocks of the rendered spec, because that is the only
place Bikeshed records it. That data then lives in `cross-references.json` and is
rendered from there.
