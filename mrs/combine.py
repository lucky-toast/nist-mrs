import argparse
import json
import sys
from pathlib import Path

ROOT_FILES = {
    "patterns.json": "patterns",
    "evaluator_catalog.json": "evaluatorCatalog",
}


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def combine(split_dir):
    split_dir = Path(split_dir)
    print(f"Scanning input directory: {split_dir}")

    print("  Loading metadata...")
    document = load(split_dir / "metadata.json")
    print("    Metadata loaded.")

    for filename, key in ROOT_FILES.items():
        path = split_dir / filename
        if path.exists():
            print(f"  Loading {key} from: {path}")
            document[key] = load(path)

    tables_dir = split_dir / "tables"
    if tables_dir.is_dir():
        print(f"  Loading tables from: {tables_dir}")
        document["tables"] = []
        for path in sorted(tables_dir.glob("*.json")):
            table = load(path)
            document["tables"].append(table)
            print(f"    Added: {path.name} (ID: {table.get('id')})")

    records_dir = split_dir / "record_types"
    print(f"  Loading record types from: {records_dir}")
    records = []
    for path in sorted(records_dir.glob("*.json")):
        record = load(path)
        records.append(record)
        print(f"    Added: {path.name} (ID: {record.get('id')})")
    document["recordTypes"] = sorted(records, key=lambda record: str(record.get("id")).zfill(8))
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(description="Merge partial MRS JSON files into one document.")
    parser.add_argument("-i", "--input", required=True, help="split directory")
    parser.add_argument("-o", "--output", required=True, help="combined JSON file")
    args = parser.parse_args(argv)
    try:
        document = combine(args.input)
    except json.JSONDecodeError as error:
        print(f"Invalid JSON: {error}", file=sys.stderr)
        return 1
    except FileNotFoundError as error:
        print(f"Missing file: {error.filename}", file=sys.stderr)
        return 1
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(document, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"Wrote {args.output} ({len(document['recordTypes'])} record types)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
