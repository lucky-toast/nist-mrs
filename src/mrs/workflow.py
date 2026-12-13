from dataclasses import dataclass
from pathlib import Path

from mrs.completeness import CompletenessReport, measure
from mrs.partials import combine, write_json
from mrs.source import SourceSpec
from mrs.validate import check_integrity, check_traceability, validate
from mrs.view import render_review

RULE = "=" * 64


@dataclass(frozen=True)
class SpecLayout:
    name: str
    root: Path

    @property
    def source(self) -> Path:
        return self.root / "source" / f"{self.name}.html"

    @property
    def partials(self) -> Path:
        return self.root / "mrs"

    def build_directory(self, build_root: Path) -> Path:
        return build_root / self.name


@dataclass
class BuildResult:
    violations: list
    report: CompletenessReport | None
    outputs: dict[str, Path]

    @property
    def succeeded(self) -> bool:
        return not self.violations and self.report is not None


def run_build(layout: SpecLayout, build_root: Path, log=print) -> BuildResult:
    output = layout.build_directory(build_root)
    output.mkdir(parents=True, exist_ok=True)
    outputs = {
        "mrs": output / f"{layout.name}.mrs.json",
        "review": output / "review.html",
        "completeness": output / "completeness.md",
    }

    log(RULE)
    log(f"  STARTING WORKFLOW: {layout.name}")
    log(RULE)
    log(f"    [Partials dir]  {layout.partials}")
    log(f"    [Original spec] {layout.source}")
    log(f"    [Combined MRS]  {outputs['mrs']}")
    log(f"    [Review page]   {outputs['review']}")
    log(RULE)

    log("[1/5] Combining partial files")
    document = combine(layout.partials, on_event=lambda event: log(f"    + {event.path.relative_to(layout.partials)}: {event.summary}"))
    write_json(outputs["mrs"], document)

    log("[2/5] Validating against the MRS schema")
    violations = validate(document) or check_integrity(document)
    if violations:
        return _fail(violations, outputs, log)
    log("    ✔ Valid")

    log("[3/5] Tracing every record back to the original spec")
    source = SourceSpec.parse(layout.source.read_text(encoding="utf-8"))
    violations = check_traceability(document, source)
    if violations:
        return _fail(violations, outputs, log)
    citations = sum(len(requirement["sources"]) for requirement in document["requirements"])
    log(f"    ✔ {citations} quotes and every anchor found in the spec")

    log("[4/5] Measuring completeness")
    report = measure(document, source)
    outputs["completeness"].write_text(report.markdown(layout.name), encoding="utf-8")
    log(report.summary())

    log("[5/5] Rendering the review page from the MRS")
    outputs["review"].write_text(render_review(document, source, report), encoding="utf-8")
    log(f"    ✔ Wrote {outputs['review'].name}")

    log(RULE)
    log(f"  WORKFLOW COMPLETE: {layout.name}")
    log(RULE)
    return BuildResult([], report, outputs)


def _fail(violations: list, outputs: dict[str, Path], log) -> BuildResult:
    log(f"    ✘ {len(violations)} violation(s):")
    for violation in violations[:25]:
        log(f"      - {violation}")
    return BuildResult(violations, None, outputs)
