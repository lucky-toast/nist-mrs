import argparse
import sys
from pathlib import Path

from mrs.document import MrsDocument
from mrs.partials import combine, read_json, write_json
from mrs.postprocess import postprocess
from mrs.render import render
from mrs.validate import check_references, validate
from mrs.verify import compare
from mrs.workflow import SpecLayout, bootstrap, fidelity_markdown, run_build


def command_extract(arguments) -> int:
    written, unmodeled = bootstrap(Path(arguments.source).read_text(encoding="utf-8"), Path(arguments.partials))
    print(f"Wrote {len(written)} partial files to {arguments.partials}")
    if unmodeled:
        print(f"Kept {len(unmodeled)} elements without a specific kind as generic elements: {sorted(set(unmodeled))}")
    return 0


def command_combine(arguments) -> int:
    document = combine(Path(arguments.partials), on_event=lambda event: print(f"+ {event.path}: {event.summary}"))
    write_json(Path(arguments.output), document)
    print(f"Wrote {arguments.output}")
    return 0


def command_validate(arguments) -> int:
    document = read_json(Path(arguments.mrs))
    violations = validate(document) or check_references(document)
    for violation in violations:
        print(violation)
    print("Valid" if not violations else f"{len(violations)} violation(s)")
    return 1 if violations else 0


def command_render(arguments) -> int:
    result = postprocess(render(MrsDocument(read_json(Path(arguments.mrs)))))
    Path(arguments.output).write_text(result.html, encoding="utf-8")
    print(f"Wrote {arguments.output} ({result.backreferences} back-reference ids)")
    for anchor in result.broken_anchors:
        print(f"Broken internal anchor: {anchor}")
    return 0


def command_verify(arguments) -> int:
    report = compare(Path(arguments.original).read_text(encoding="utf-8"), Path(arguments.regenerated).read_text(encoding="utf-8"))
    print(report.summary())
    if arguments.report:
        Path(arguments.report).write_text(fidelity_markdown(Path(arguments.original).stem, report), encoding="utf-8")
    return 0 if report.is_exact or not arguments.strict else 1


def command_build(arguments) -> int:
    root = Path(arguments.spec_dir)
    result = run_build(SpecLayout(root.name, root), Path(arguments.build_dir))
    if not result.succeeded:
        return 1
    return 0 if result.report.is_exact or not arguments.strict else 1


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="mrs", description="Machine-readable specification pipeline")
    commands = root.add_subparsers(dest="command", required=True)

    extract = commands.add_parser("extract", help="Bootstrap MRS partial files from a rendered spec")
    extract.add_argument("source")
    extract.add_argument("partials")
    extract.set_defaults(handler=command_extract)

    combine_parser = commands.add_parser("combine", help="Merge partial files into one MRS document")
    combine_parser.add_argument("partials")
    combine_parser.add_argument("-o", "--output", required=True)
    combine_parser.set_defaults(handler=command_combine)

    validate_parser = commands.add_parser("validate", help="Validate an MRS document against the schema")
    validate_parser.add_argument("mrs")
    validate_parser.set_defaults(handler=command_validate)

    render_parser = commands.add_parser("render", help="Render and post-process HTML from an MRS document")
    render_parser.add_argument("mrs")
    render_parser.add_argument("-o", "--output", required=True)
    render_parser.set_defaults(handler=command_render)

    verify = commands.add_parser("verify", help="Compare regenerated HTML with the original")
    verify.add_argument("original")
    verify.add_argument("regenerated")
    verify.add_argument("--report")
    verify.add_argument("--strict", action="store_true", help="Fail unless the match is exact")
    verify.set_defaults(handler=command_verify)

    build = commands.add_parser("build", help="Run combine, validate, render, post-process, and verify")
    build.add_argument("spec_dir")
    build.add_argument("--build-dir", default="build")
    build.add_argument("--strict", action="store_true", help="Fail unless the match is exact")
    build.set_defaults(handler=command_build)
    return root


def main(argv: list[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    return arguments.handler(arguments)


if __name__ == "__main__":
    sys.exit(main())
