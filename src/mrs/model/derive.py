import re

from mrs.document import MrsDocument, Section, iter_inline, plain_text, split_for_values
from mrs.model.grammar import parse_condition
from mrs.model.steps import parse_step, prose, step_is_formal, strip_period
from mrs.model.tokens import normalize_sentence, tokenize
from mrs.requirements import extract_requirements

MODEL_VERSION = "0.2.0"
NON_NORMATIVE_CLASSES = frozenset({"note", "example", "XXX", "issue", "big-issue"})
NON_NORMATIVE_SECTIONS = frozenset({"acknowledgments", "ipr", "conformance", "index", "references", "idl-index"})


def classes_of(block: dict) -> set[str]:
    return set(block.get("class", "").split())


def is_non_normative(block: dict) -> bool:
    return bool(classes_of(block) & NON_NORMATIVE_CLASSES)


def sentence(nodes: list) -> str:
    return normalize_sentence(plain_text(nodes))


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


class ModelBuilder:
    def __init__(self, document: MrsDocument):
        self.document = document
        self.algorithms: list[dict] = []

    def build(self) -> dict:
        normative = [section for section in self.document.walk() if self._normative(section)]
        for section in normative:
            self._collect_algorithms(section, section.content, section.algorithm)
        return {
            "mrsVersion": MODEL_VERSION,
            "spec": self._spec(),
            "sections": self._outline(),
            "definitions": self._definitions(),
            "algorithms": self.algorithms,
            "conformance": self._conformance(),
            "idl": self._idl(normative),
            "crossReferences": self.document.cross_references,
        }

    def _normative(self, section: Section) -> bool:
        node = section
        while node is not None:
            if node.id in NON_NORMATIVE_SECTIONS or node.generated:
                return False
            node = node.parent
        return True

    def _spec(self) -> dict:
        spec = self.document.spec
        return {"title": spec["title"], "status": spec["status"], "updated": spec["updated"]["date"]}

    def _outline(self) -> list[dict]:
        outline = []
        for section in self.document.walk():
            if section.generated:
                continue
            entry = {"id": section.id, "title": " ".join(plain_text(section.title).split())}
            if section.number:
                entry["number"] = section.number
            if section.parent:
                entry["parent"] = section.parent.id
            outline.append(entry)
        return outline

    def _definitions(self) -> list[dict]:
        definitions = []
        for section in self.document.walk():
            if section.generated:
                continue
            attrs = section.data.get("attrs", {})
            if "data-dfn-type" in attrs:
                definitions.append(self._definition(section.id, attrs, section.title, section, sentence(section.title)))
            for block in self._blocks_with_text(section.content):
                for node in iter_inline([block]):
                    if node.get("kind") == "dfn":
                        attributes = {**node.get("attrs", {}), "data-dfn-type": node["dfnType"]}
                        definitions.append(self._definition(node["id"], attributes, node["content"], section, sentence(block["content"])))
        return definitions

    def _definition(self, definition_id: str, attrs: dict, content: list, section: Section, context: str) -> dict:
        texts = attrs["data-lt"].split("|") if attrs.get("data-lt") else [" ".join(plain_text(content).split())]
        definition = {
            "id": definition_id,
            "term": texts[0],
            "type": attrs["data-dfn-type"],
            "section": section.id,
            "definedIn": context,
        }
        if len(texts) > 1:
            definition["aliases"] = texts[1:]
        if attrs.get("data-dfn-for"):
            definition["for"] = split_for_values(attrs["data-dfn-for"])
        return definition

    def _blocks_with_text(self, blocks: list[dict]):
        for block in blocks:
            if block["kind"] in ("paragraph", "inline", "preformatted"):
                yield block
            for item in block.get("items", []):
                yield from self._blocks_with_text(item["content"])
            if block["kind"] in ("container", "element"):
                yield from self._blocks_with_text(block["content"])
            for group in block.get("groups", []):
                for row in group["rows"]:
                    for cell in row["cells"]:
                        yield from self._blocks_with_text(cell["content"])

    def _collect_algorithms(self, section: Section, blocks: list[dict], name: str | None, owner: str | None = None, container: dict | None = None):
        for index, block in enumerate(blocks):
            if is_non_normative(block):
                continue
            if block["kind"] == "container":
                attrs = block.get("attrs", {})
                self._collect_algorithms(section, block["content"], attrs.get("data-algorithm"), attrs.get("data-algorithm-for"), block)
            elif block["kind"] == "definitionList":
                term = name
                for item in block["items"]:
                    if item["role"] == "term":
                        term = " ".join(plain_text([node for content in item["content"] for node in content.get("content", [])]).split()) or name
                    else:
                        self._collect_algorithms(section, item["content"], term, owner)
            elif block["kind"] == "list" and block["ordered"]:
                header = blocks[index - 1] if index > 0 and blocks[index - 1]["kind"] in ("paragraph", "inline") else None
                self.algorithms.append(self._algorithm(section, block, header, name, owner))

    def _algorithm(self, section: Section, steps: dict, header: dict | None, name: str | None, owner: str | None) -> dict:
        header_nodes = header["content"] if header else []
        defined = next((node for node in iter_inline([header]) if node.get("kind") == "dfn"), None) if header else None
        algorithm_name = name or (" ".join(plain_text(defined["content"]).split()) if defined else section.algorithm or plain_text(section.title))
        algorithm_id = defined["id"] if defined else f"{section.id}--{slug(algorithm_name)}-{len(self.algorithms) + 1}"
        algorithm = {"id": algorithm_id, "name": " ".join(algorithm_name.split()), "section": section.id}
        if owner:
            algorithm["for"] = owner
        if header:
            algorithm["description"] = sentence(header_nodes)
            parameters = self._parameters(header_nodes)
            if parameters:
                algorithm["parameters"] = parameters
        algorithm["steps"] = self._steps(steps, algorithm_id, "")
        return algorithm

    def _parameters(self, nodes: list) -> list[dict]:
        tokens = tokenize(nodes)
        given = next((index for index, token in enumerate(tokens) if token.text in ("given", "with")), None)
        if given is None:
            return []
        parameters, seen = [], set()
        for index in range(given, len(tokens)):
            token = tokens[index]
            if token.kind == "var" and token.text not in seen:
                seen.add(token.text)
                parameter = {"name": token.text}
                if any(tokens[back].text == "optional" for back in range(max(given, index - 3), index)):
                    parameter["optional"] = True
                parameters.append(parameter)
        return parameters

    def _steps(self, list_block: dict, algorithm_id: str, prefix: str) -> list[dict]:
        steps = []
        for position, item in enumerate(list_block["items"], start=1):
            number = f"{prefix}{position}"
            blocks = [block for block in item["content"] if not is_non_normative(block)]
            lead = next((block for block in blocks if block["kind"] in ("paragraph", "inline")), None)
            tokens = tokenize(lead["content"]) if lead else []
            step = parse_step(tokens) if tokens else {"kind": "other", "text": {"kind": "prose", "text": ""}}
            step["id"] = f"{algorithm_id}-step-{number}"
            step["source"] = sentence(lead["content"]) if lead else ""
            step["formal"] = step_is_formal(step)
            conditions = [block for block in blocks if block["kind"] == "list" and not block["ordered"]]
            if conditions:
                step["conditions"] = [
                    self._condition_item(condition_item) for condition_list in conditions for condition_item in condition_list["items"]
                ]
            for block in blocks:
                if block["kind"] == "list" and block["ordered"]:
                    step.setdefault("steps", []).extend(self._steps(block, algorithm_id, f"{number}."))
                elif block["kind"] == "definitionList":
                    step.setdefault("cases", []).extend(self._cases(block, algorithm_id, number))
            steps.append(step)
        return steps

    def _cases(self, switch: dict, algorithm_id: str, number: str) -> list[dict]:
        cases = []
        for item in switch["items"]:
            if item["role"] == "term":
                label = sentence([node for block in item["content"] for node in block.get("content", [])])
                cases.append({"when": label, "steps": []})
            elif cases:
                for block in item["content"]:
                    if block["kind"] == "list" and block["ordered"]:
                        prefix = f"{number}.{slug(cases[-1]['when'])}."
                        cases[-1]["steps"].extend(self._steps(block, algorithm_id, prefix))
        return cases

    def _condition_item(self, item: dict) -> dict:
        lead = next((block for block in item["content"] if block["kind"] in ("paragraph", "inline")), None)
        tokens = strip_period(tokenize(lead["content"])) if lead else []
        return parse_condition(tokens) or prose(tokens)

    def _conformance(self) -> list[dict]:
        return extract_requirements(self.document)

    def _idl(self, sections: list[Section]) -> list[dict]:
        blocks = []
        for section in sections:
            for block in _iter_preformatted(section.content):
                if "idl" in classes_of(block):
                    blocks.append({"section": section.id, "text": plain_text(block["content"]).strip()})
        return blocks


def _iter_preformatted(blocks: list[dict]):
    for block in blocks:
        if block["kind"] == "preformatted":
            yield block
        for item in block.get("items", []):
            yield from _iter_preformatted(item["content"])
        if block["kind"] in ("container", "element"):
            yield from _iter_preformatted(block["content"])


def derive_model(document: MrsDocument) -> dict:
    return ModelBuilder(document).build()


def iter_steps(steps: list[dict]):
    for step in steps:
        yield step
        yield from iter_steps(step.get("steps", []))
        for case in step.get("cases", []):
            yield from iter_steps(case["steps"])
