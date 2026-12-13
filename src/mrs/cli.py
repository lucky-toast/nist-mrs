import argparse
import json
import sys
from pathlib import Path

from mrs.completeness import measure
from mrs.partials import combine, read_json, write_json
from mrs.source import SourceSpec
from mrs.validate import check_integrity, check_traceability, validate
from mrs.view import render_review
from mrs.workflow import SpecLayout, run_build


def layout_of(spec_dir: str) -> SpecLayout:
    root = Path(spec_dir)
    return SpecLayout(root.name, root)


def source_of(layout: SpecLayout) -> SourceSpec:
    return SourceSpec.parse(layout.source.read_text(encoding="utf-8"))


def command_index(arguments) -> int:
    source = source_of(layout_of(arguments.spec_dir))
    sections = [section for section in source.sections.values() if section.number and (not arguments.section or section.id == arguments.section)]
    worklist = [
        {
            "section": section.id,
            "number": section.number,
            "title": section.title,
            "units": [{"kind": unit.kind, "anchor": unit.anchor, "text": unit.text} for unit in source.units if unit.section == section.id],
            **({"text": section.text} if arguments.text else {}),
        }
        for section in sections
    ]
    print(json.dumps(worklist, ensure_ascii=False, indent=2))
    return 0


def command_combine(arguments) -> int:
    document = combine(Path(arguments.partials), on_event=lambda event: print(f"+ {event.path}: {event.summary}"))
    write_json(Path(arguments.output), document)
    print(f"Wrote {arguments.output}")
    return 0


def command_validate(arguments) -> int:
    layout = layout_of(arguments.spec_dir)
    document = combine(layout.partials)
    violations = validate(document) + check_integrity(document) + check_traceability(document, source_of(layout))
    for violation in violations:
        print(violation)
    print("Valid" if not violations else f"{len(violations)} violation(s)")
    return 1 if violations else 0


def command_check(arguments) -> int:
    layout = layout_of(arguments.spec_dir)
    report = measure(combine(layout.partials), source_of(layout))
    print(report.summary())
    if arguments.missing:
        for capture in report.captures.values():
            for unit in capture.missing:
                print(f"  missing {unit.kind} #{unit.section}: {unit.text[:160]}")
    return 0 if report.complete or not arguments.strict else 1


def command_render(arguments) -> int:
    layout = layout_of(arguments.spec_dir)
    source = source_of(layout)
    document = read_json(Path(arguments.mrs)) if arguments.mrs else combine(layout.partials)
    Path(arguments.output).write_text(render_review(document, source, measure(document, source)), encoding="utf-8")
    print(f"Wrote {arguments.output}")
    return 0


def command_build(arguments) -> int:
    result = run_build(layout_of(arguments.spec_dir), Path(arguments.build_dir))
    if not result.succeeded:
        return 1
    return 0 if result.report.complete or not arguments.strict else 1


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="mrs", description="Machine-readable specification pipeline")
    commands = root.add_subparsers(dest="command", required=True)

    index = commands.add_parser("index", help="List the normative units of the original spec, as an authoring worklist")
    index.add_argument("spec_dir")
    index.add_argument("--section")
    index.add_argument("--text", action="store_true", help="Include each section's full text")
    index.set_defaults(handler=command_index)

    combine_parser = commands.add_parser("combine", help="Merge partial files into one MRS document")
    combine_parser.add_argument("partials")
    combine_parser.add_argument("-o", "--output", required=True)
    combine_parser.set_defaults(handler=command_combine)

    validate_parser = commands.add_parser("validate", help="Validate the MRS against the schema and trace it to the spec")
    validate_parser.add_argument("spec_dir")
    validate_parser.set_defaults(handler=command_validate)

    check = commands.add_parser("check", help="Report how completely the MRS captures the spec")
    check.add_argument("spec_dir")
    check.add_argument("--missing", action="store_true", help="List uncaptured units")
    check.add_argument("--strict", action="store_true", help="Fail unless every unit is captured")
    check.set_defaults(handler=command_check)

    render = commands.add_parser("render", help="Render the side-by-side review page from the MRS")
    render.add_argument("spec_dir")
    render.add_argument("--mrs", help="A combined MRS file; defaults to the spec's partials")
    render.add_argument("-o", "--output", required=True)
    render.set_defaults(handler=command_render)

    build = commands.add_parser("build", help="Combine, validate, trace, measure completeness, and render")
    build.add_argument("spec_dir")
    build.add_argument("--build-dir", default="build")
    build.add_argument("--strict", action="store_true", help="Fail unless every unit is captured")
    build.set_defaults(handler=command_build)
    return root


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    return arguments.handler(arguments)


if __name__ == "__main__":
    sys.exit(main())
