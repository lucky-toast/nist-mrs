from dataclasses import dataclass
from pathlib import Path

from mrs.document import MrsDocument, iter_inline
from mrs.extract import extract
from mrs.model.coverage import CoverageReport, measure
from mrs.model.derive import derive_model
from mrs.model.view import render_view
from mrs.partials import combine, split, write_json
from mrs.postprocess import postprocess
from mrs.render import render
from mrs.requirements import extract_requirements
from mrs.validate import check_references, validate, validate_model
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

    @property
    def model(self) -> Path:
        return self.root / "requirements.json"

    def build_directory(self, build_root: Path) -> Path:
        return build_root / self.name


@dataclass
class BuildResult:
    violations: list
    coverage: CoverageReport | None
    fidelity: FidelityReport | None
    outputs: dict[str, Path]

    @property
    def succeeded(self) -> bool:
        return not self.violations and self.coverage is not None and self.coverage.complete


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
        "model": layout.model,
        "view": output / "requirements.html",
        "coverage": output / "coverage-report.md",
        "html": output / f"{layout.name}.html",
        "fidelity": output / "extraction-check.md",
    }
    source = layout.source.read_text(encoding="utf-8")

    log(RULE)
    log(f"  STARTING WORKFLOW: {layout.name}")
    log(RULE)
    log(f"    [Partials dir]       {layout.partials}")
    log(f"    [Original HTML]      {layout.source}")
    log(f"    [Requirements model] {outputs['model']}")
    log(f"    [Requirements view]  {outputs['view']}")
    log(RULE)

    log("[1/6] Combining partial files")
    document = combine(layout.partials, on_event=lambda event: log(f"    + {event.path.relative_to(layout.partials)}: {event.summary}"))
    write_json(outputs["mrs"], document)

    log("[2/6] Validating the document against the MRS schema")
    violations = validate(document) or check_references(document)
    if violations:
        return _fail(violations, outputs, log)
    log("    ✔ Valid")

    log("[3/6] Deriving the requirements model")
    mrs = MrsDocument(document)
    model = derive_model(mrs)
    violations = validate_model(model)
    if violations:
        return _fail(violations, outputs, log)
    write_json(outputs["model"], model)
    log(f"    ✔ {len(model['definitions'])} definitions, {len(model['algorithms'])} algorithms, {len(model['conformance'])} conformance statements, {len(model['idl'])} IDL blocks")

    log("[4/6] Rendering the requirements view from the model only")
    view = render_view(model)
    outputs["view"].write_text(view, encoding="utf-8")
    log(f"    ✔ Wrote {outputs['view'].name}")

    log("[5/6] Measuring coverage against the original")
    coverage = measure(source, view, model)
    outputs["coverage"].write_text(coverage.markdown(layout.name), encoding="utf-8")
    log(coverage.summary())

    log("[6/6] Extraction check: re-rendering the document layer")
    html = postprocess(render(mrs)).html
    outputs["html"].write_text(html, encoding="utf-8")
    fidelity = compare(source, html)
    outputs["fidelity"].write_text(fidelity_markdown(layout.name, fidelity), encoding="utf-8")
    log(f"    {'✔ Nothing lost in extraction' if fidelity.is_exact else '! Extraction lost content; see ' + outputs['fidelity'].name}")

    log(RULE)
    log(f"  WORKFLOW {'COMPLETE' if coverage.complete else 'INCOMPLETE'}: {layout.name}")
    log(RULE)
    return BuildResult([], coverage, fidelity, outputs)


def _fail(violations: list, outputs: dict[str, Path], log) -> BuildResult:
    log(f"    ✘ {len(violations)} violation(s); most relevant first:")
    for violation in violations[:10]:
        log(f"      - {violation}")
    return BuildResult(violations, None, None, outputs)


def fidelity_markdown(name: str, report: FidelityReport) -> str:
    rows = [
        ("Structure (canonical DOM lines)", report.structure),
        ("Text (word tokens)", report.text),
        ("Links (href and text)", report.links),
        ("Anchors (element ids)", report.ids),
    ]
    table = "\n".join(f"| {label} | {score.ratio:.2%} | {score.matched} / {score.total} |" for label, score in rows)
    diff = "\n".join(report.diff) if report.diff else "No differences."
    return f"""# Extraction check: {name}

The document layer of the MRS is re-rendered and compared with the original to confirm that extraction lost nothing.
This is a check on the extractor, not on the requirements model; see coverage-report.md for that.

| Measure | Score | Matched |
|---|---|---|
{table}

## Canonical diff

```diff
{diff}
```
"""
