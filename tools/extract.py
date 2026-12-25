"""Extract translatable UI strings from the Strix Python and Go sources.

Output: strings.json  {"python": [...], "go": [...]}
Each entry: {key, text, template, kind, file, line}
  key      : canonical lookup key (exact text, or template skeleton for dynamic strings)
  template : list of literal chunks / placeholder markers, or None for exact strings
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

MARK = "\ue000{}\ue001"


def is_docstring(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> bool:
    parent = parents.get(node)
    if isinstance(parent, ast.Expr):
        grand = parents.get(parent)
        if isinstance(grand, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            return bool(grand.body and grand.body[0] is parent)
    return False


def looks_human(text: str) -> bool:
    if len(text) < 2 or len(text) > 900:
        return False
    if not re.search(r"[A-Za-z]", text):
        return False
    if "\n" in text and len(text) > 400:
        return False
    low = text.strip().lower()
    if low in {"true", "false", "none", "null", "info", "error", "warning", "debug"}:
        return False
    if re.fullmatch(r"[a-z0-9_\-./:\\ ]+", text) and " " not in text:
        # single token identifiers / paths / flags
        return False
    if text.startswith(("http://", "https://", "#", "--")) and " " not in text:
        return False
    if "://" in text and " " not in text:
        return False
    if re.fullmatch(r"[\w./\\-]+\.(py|md|json|yaml|yml|txt|go|exe|log|db)", text):
        return False
    if re.search(r"[\x00-\x08\x0b-\x1f]", text):
        return False
    # HTML / asset blobs (viewer pages, embedded images) are not UI copy
    if re.search(r"class=|src=|</|/>|base64|data:image", text):
        return False
    if text.count("{") != text.count("}"):
        return False
    # Command lines must stay runnable; only aligned help rows (command + 2+
    # spaces + description) are worth translating.
    if re.match(r"^\s*strix\s+[-\w]", text) and not re.match(r"^\s*strix\s+[-\w][^\n]*?\s{2,}\S", text):
        return False
    # needs a space, or be a short capitalised label / trailing ellipsis
    if " " in text:
        return True
    return bool(re.fullmatch(r"[A-Z][A-Za-z0-9/&'+-]{1,30}[.:!?]?", text)) or text.endswith("...")


def python_strings(root: Path) -> list[dict]:
    out: list[dict] = []
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        # Only user-facing interface code: CLI, menus, TUI backend, cloud/auth/view CLIs.
        # Agent prompts, tool descriptions and LLM-facing text must stay English.
        if not rel.startswith("interface/"):
            continue
        if rel in {"interface/viewer/report_pdf.py", "interface/viewer/server.py"}:
            continue
        if "/viewer/frontend" in rel or rel.endswith("__init__.py"):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        parents: dict[ast.AST, ast.AST] = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node

        def add(text: str, template, node) -> None:
            if template is None:
                if "\n" in text:
                    # multi-line blocks (help texts, epilogs) translate line by line
                    if len(text) <= 400 and looks_human(text):
                        out.append(
                            {
                                "key": text,
                                "text": text,
                                "template": None,
                                "file": rel,
                                "line": getattr(node, "lineno", 0),
                            }
                        )
                    for line in text.split("\n"):
                        if line.strip() and looks_human(line):
                            add(line, None, node)
                    return
                if not looks_human(text):
                    return
                out.append(
                    {
                        "key": text,
                        "text": text,
                        "template": None,
                        "file": rel,
                        "line": getattr(node, "lineno", 0),
                    }
                )
            else:
                literal = "".join(template)
                if not re.search(r"[A-Za-z]{2,}", literal):
                    return
                if not looks_human(re.sub(r"\ue000\d+\ue001", "X", literal)):
                    return
                out.append(
                    {
                        "key": literal,
                        "text": literal,
                        "template": template,
                        "file": rel,
                        "line": getattr(node, "lineno", 0),
                    }
                )

        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if is_docstring(node, parents):
                    continue
                add(node.value, None, node)
            elif isinstance(node, ast.JoinedStr):
                # skip if this JoinedStr is the format_spec of another f-string
                chunks: list[str] = []
                idx = 0
                ok = True
                for part in node.values:
                    if isinstance(part, ast.Constant) and isinstance(part.value, str):
                        chunks.append(part.value)
                    elif isinstance(part, ast.FormattedValue):
                        if part.format_spec is not None or part.conversion not in (-1, None):
                            chunks.append(MARK.format(idx))
                        else:
                            chunks.append(MARK.format(idx))
                        idx += 1
                    else:
                        ok = False
                if ok and idx > 0:
                    add("".join(chunks), chunks, node)
    return out


GO_STR = re.compile(r'"((?:[^"\\\n]|\\.)*)"', re.S)
GO_VERB = re.compile(r"%(?:\[[0-9]+\])?[-+# 0]*[0-9]*(?:\.[0-9]+)?[a-zA-Z%]")


def go_unescape(s: str) -> str:
    return json.loads('"' + s + '"')


def go_strings(root: Path) -> list[dict]:
    out: list[dict] = []
    for path in sorted(root.rglob("*.go")):
        if path.name.endswith("_test.go"):
            continue
        rel = path.relative_to(root).as_posix()
        src = path.read_text(encoding="utf-8")
        # strip comments so literals inside them are ignored
        for m in GO_STR.finditer(src):
            raw = m.group(1)
            try:
                value = go_unescape(raw)
            except Exception:
                continue
            line = src.count("\n", 0, m.start()) + 1
            verbs = [v for v in GO_VERB.findall(value) if v != "%%"]
            if verbs:
                template = []
                pos = 0
                idx = 0
                for vm in GO_VERB.finditer(value):
                    if vm.group(0) == "%%":
                        continue
                    template.append(value[pos : vm.start()])
                    template.append(MARK.format(idx))
                    idx += 1
                    pos = vm.end()
                template.append(value[pos:])
                literal = "".join(template)
                if not looks_human(re.sub(r"\ue000\d+\ue001", "X", literal)):
                    continue
                out.append(
                    {"key": literal, "text": value, "template": template, "file": rel, "line": line}
                )
            else:
                if not looks_human(value):
                    continue
                out.append({"key": value, "text": value, "template": None, "file": rel, "line": line})
    return out


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import paths

    src = Path(sys.argv[1]) if len(sys.argv) > 1 else paths.SRC
    out_path = Path(__file__).with_name("strings.json")
    py = python_strings(src / "strix")
    go = go_strings(src / "strix" / "interface" / "tui")
    # de-duplicate by key
    seen = set()
    py2 = []
    for item in py:
        if item["key"] in seen:
            continue
        seen.add(item["key"])
        py2.append(item)
    seen = set()
    go2 = []
    for item in go:
        if item["key"] in seen:
            continue
        seen.add(item["key"])
        go2.append(item)
    data = {"python": py2, "go": go2}
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("python strings:", len(py2), "go strings:", len(go2))
    chars = sum(len(i["key"]) for i in py2 + go2)
    print("total chars:", chars)


if __name__ == "__main__":
    main()
