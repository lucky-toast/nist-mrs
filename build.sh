#!/usr/bin/env bash
set -euo pipefail

INPUT_DIR="$(cd "${1:?usage: build.sh <split-dir> [name]}" && pwd)"
NAME="${2:-$(basename "$INPUT_DIR")}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
SCHEMA="$ROOT/schema/mrs.schema.json"
MASTER="$ROOT/build/$NAME.json"
HTML="$ROOT/build/$NAME.html"
RULE="============================================================"

echo "$RULE"
echo "    STARTING WORKFLOW: $NAME"
echo "$RULE"
echo
echo "  Configuration:"
echo "  [Input Split Dir]  $INPUT_DIR"
echo "  [Schema File]      $SCHEMA"
echo "  [Master JSON]      $MASTER"
echo "  [Final HTML]       $HTML"
echo "$RULE"

cd "$ROOT"
echo
echo "[1/4] Combining Split Files..."
python3 -m mrs.combine -i "$INPUT_DIR" -o "$MASTER"
echo
echo "[2/4] Validating Against Schema..."
python3 -m mrs.validate "$MASTER" -s "$SCHEMA"
echo
echo "[3/4] Transforming to HTML..."
python3 -m mrs.transform "$MASTER" -o "$HTML"
echo
echo "[4/4] Post-processing HTML..."
python3 -m mrs.postprocess "$HTML"
echo
echo "$RULE"
echo "    WORKFLOW COMPLETE: $HTML"
echo "$RULE"
