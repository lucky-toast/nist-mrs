from html import escape

from mrs.model.grammar import is_formal, say
from mrs.model.steps import say_step

STYLE = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#111418);--ink:light-dark(#14110f,#e8e6e3);--muted:light-dark(#5b5f66,#a4a9b0);--line:light-dark(#d9dce1,#30353c);--accent:light-dark(#1d2bd8,#8f9bff);--formal:light-dark(#0b7a3b,#5fd08f)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:70rem;margin:0 auto;padding:2rem 1rem}h1{font-size:2rem;line-height:1.1}h2{margin-top:2.5rem;border-bottom:1px solid var(--line)}
table{border-collapse:collapse;width:100%}th,td{border:1px solid var(--line);padding:.4rem .5rem;text-align:start;vertical-align:top}
ol.steps{padding-inline-start:1.6rem}ol.steps li{margin:.25rem 0}.kind{font:12px/1.4 ui-monospace,monospace;color:var(--muted);margin-inline-end:.4rem}
.formal .kind{color:var(--formal)}code{overflow-wrap:anywhere}pre{overflow-x:auto;border:1px solid var(--line);padding:.75rem}
section.algorithm{border-inline-start:3px solid var(--accent);padding-inline-start:1rem;margin:1.5rem 0}.muted{color:var(--muted)}
"""


def render_view(model: dict) -> str:
    sections = {section["id"]: section for section in model["sections"]}
    body = [
        f"<h1>{escape(model['spec']['title'])}: machine-readable requirements</h1>",
        f"<p class=\"muted\">Generated from the MRS alone. {escape(model['spec']['status'])}, updated {escape(model['spec']['updated'])}.</p>",
        _definitions(model["definitions"], sections),
        _algorithms(model["algorithms"], sections),
        _conformance(model["conformance"], sections),
        _idl(model["idl"]),
    ]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(model['spec']['title'])} requirements</title>
<style>{STYLE}</style>
</head>
<body>
<main>
{chr(10).join(body)}
</main>
</body>
</html>
"""


def _section_label(sections: dict, section_id: str) -> str:
    section = sections.get(section_id, {"title": section_id})
    return f"§ {section['number']} {section['title']}" if section.get("number") else f"§ {section['title']}"


def _definitions(definitions: list[dict], sections: dict) -> str:
    rows = "".join(
        f'<tr data-unit="definition" data-id="{escape(definition["id"])}"><td><dfn>{escape(definition["term"])}</dfn></td>'
        f'<td>{escape(definition["type"])}{escape(" for " + ", ".join(definition["for"])) if definition.get("for") else ""}</td>'
        f'<td>{escape(_section_label(sections, definition["section"]))}</td></tr>'
        for definition in definitions
    )
    return f"<h2>Definitions</h2><table><thead><tr><th>Term</th><th>Kind</th><th>Section</th></tr></thead><tbody>{rows}</tbody></table>"


def _algorithms(algorithms: list[dict], sections: dict) -> str:
    parts = ["<h2>Algorithms</h2>"]
    for algorithm in algorithms:
        parameters = ", ".join(
            f"{parameter['name']}{' (optional)' if parameter.get('optional') else ''}" for parameter in algorithm.get("parameters", [])
        )
        owner = f" for {escape(algorithm['for'])}" if algorithm.get("for") else ""
        parts.append(
            f'<section class="algorithm" data-unit="algorithm" data-id="{escape(algorithm["id"])}">'
            f"<h3>{escape(algorithm['name'])}{owner}</h3>"
            f'<p class="muted">{escape(_section_label(sections, algorithm["section"]))}'
            f"{' · parameters: ' + escape(parameters) if parameters else ''}</p>"
            f"{_steps(algorithm['steps'])}</section>"
        )
    return "".join(parts)


def _steps(steps: list[dict]) -> str:
    items = []
    for step in steps:
        text = say_step(step) if step["formal"] else step["source"]
        marker = "formal" if step["formal"] else "prose"
        conditions = "".join(
            f"<li data-unit=\"condition\" class=\"{'formal' if is_formal(condition) else 'prose'}\">{escape(say(condition))}</li>"
            for condition in step.get("conditions", [])
        )
        nested = _steps(step["steps"]) if step.get("steps") else ""
        nested += "".join(
            f'<dl class="case"><dt>{escape(case["when"])}</dt><dd>{_steps(case["steps"])}</dd></dl>' for case in step.get("cases", [])
        )
        items.append(
            f'<li class="{marker}" data-unit="step" data-id="{escape(step["id"])}"><span class="kind">{escape(step["kind"])}</span>'
            f'<span class="text">{escape(text)}</span>{f"<ul>{conditions}</ul>" if conditions else ""}{nested}</li>'
        )
    return f'<ol class="steps">{"".join(items)}</ol>'


def _conformance(requirements: list[dict], sections: dict) -> str:
    rows = "".join(
        f'<tr data-unit="conformance" data-id="{escape(requirement["id"])}"><td>{escape(_section_label(sections, requirement["section"]))}</td>'
        f'<td>{escape(requirement["level"])}</td>'
        f'<td>{escape(say(requirement["appliesWhen"])) if requirement.get("appliesWhen") else "Always"}</td>'
        f'<td>{escape(requirement["statement"])}</td></tr>'
        for requirement in requirements
    )
    return f"<h2>Conformance statements</h2><table><thead><tr><th>Section</th><th>Level</th><th>Applies when</th><th>Statement</th></tr></thead><tbody>{rows}</tbody></table>"


def _idl(blocks: list[dict]) -> str:
    if not blocks:
        return ""
    return "<h2>Web IDL</h2>" + "".join(f'<pre data-unit="idl">{escape(block["text"])}</pre>' for block in blocks)
