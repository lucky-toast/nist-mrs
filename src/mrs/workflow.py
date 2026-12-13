from dataclasses import dataclass
from pathlib import Path

from mrs.document import MrsDocument, iter_inline
from mrs.extract import extract
from mrs.partials import combine, split, write_json
from mrs.postprocess import postprocess
from mrs.render import render
from mrs.requirements import extract_requirements, render_requirements
from mrs.validate import check_references, validate
from mrs.verify import FidelityReport, compare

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
    report: FidelityReport | None
    outputs: dict[str, Path]

    @property
    def succeeded(self) -> bool:
        return not self.violations and self.report is not None


def bootstrap(source_html: str, partials: Path) -> tuple[list[Path], list[str]]:
    document, unmodeled = extract(source_html)
    document["requirements"] = extract_requirements(MrsDocument(document))
    return split(document, partials), unmodeled


def unmodeled_count(document: MrsDocument) -> int:
    blocks = [block for section in document.walk() for block in section.content]
    return sum(1 for node in iter_inline(blocks) if node.get("kind") in ("html", "element"))


def run_build(layout: SpecLayout, build_root: Path, log=print) -> BuildResult:
    output = layout.build_directory(build_root)
    output.mkdir(parents=True, exist_ok=True)
    outputs = {
        "mrs": output / f"{layout.name}.mrs.json",
        "html": output / f"{layout.name}.html",
        "requirements": output / "requirements.html",
        "report": output / "fidelity-report.md",
    }

    log(RULE)
    log(f"  STARTING WORKFLOW: {layout.name}")
    log(RULE)
    log("  Configuration:")
    log(f"    [Partials dir]  {layout.partials}")
    log(f"    [Original HTML] {layout.source}")
    log(f"    [Combined MRS]  {outputs['mrs']}")
    log(f"    [Final HTML]    {outputs['html']}")
    log(RULE)

    log("[1/5] Combining partial files")
    document = combine(layout.partials, on_event=lambda event: log(f"    + {event.path.relative_to(layout.partials)}: {event.summary}"))
    write_json(outputs["mrs"], document)

    log("[2/5] Validating against the MRS schema")
    violations = validate(document) or check_references(document)
    if violations:
        log(f"    ✘ {len(violations)} violation(s); most relevant first:")
        for violation in violations[:10]:
            log(f"      - {violation}")
        return BuildResult(violations, None, outputs)
    log("    ✔ Valid")

    log("[3/5] Rendering HTML from the MRS only")
    mrs = MrsDocument(document)
    html = render(mrs)
    log(f"    ✔ {len(list(mrs.walk()))} sections, {unmodeled_count(mrs)} generic elements without a specific kind")

    log("[4/5] Post-processing")
    result = postprocess(html)
    outputs["html"].write_text(result.html, encoding="utf-8")
    outputs["requirements"].write_text(render_requirements(mrs, f"{layout.name}.html"), encoding="utf-8")
    log(f"    ✔ {result.backreferences} back-reference ids assigned")
    if result.broken_anchors:
        log(f"    ! Broken internal anchors: {', '.join(result.broken_anchors)}")
    log(f"    ✔ {len(mrs.requirements)} requirements written to {outputs['requirements'].name}")

    log("[5/5] Verifying against the original")
    report = compare(layout.source.read_text(encoding="utf-8"), result.html)
    log(report.summary())
    outputs["report"].write_text(fidelity_markdown(layout.name, report), encoding="utf-8")
    log(RULE)
    log(f"  WORKFLOW COMPLETE: {layout.name}")
    log(RULE)
    return BuildResult([], report, outputs)


def fidelity_markdown(name: str, report: FidelityReport) -> str:
    rows = [
        ("Structure (canonical DOM lines)", report.structure),
        ("Text (word tokens)", report.text),
        ("Links (href and text)", report.links),
        ("Anchors (element ids)", report.ids),
    ]
    table = "\n".join(f"| {label} | {score.ratio:.2%} | {score.matched} / {score.total} |" for label, score in rows)
    diff = "\n".join(report.diff) if report.diff else "No differences."
    return f"""# Fidelity report: {name}

| Measure | Score | Matched |
|---|---|---|
{table}

## Canonical diff

```diff
{diff}
```
"""
