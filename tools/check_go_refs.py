"""List Go string literals that are compared/matched (not just displayed) but
are present in the translation memory - those must NOT be translated in the
Go source."""

import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import paths  # noqa: E402

MEMORY = paths.MEMORY
ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else paths.SRC / "strix" / "interface" / "tui"

exact = json.loads(MEMORY.read_text(encoding="utf-8"))["exact"]

LITERAL = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
CALL = re.compile(r"(==|!=|HasPrefix|HasSuffix|TrimPrefix|TrimSuffix|Contains|SplitN?|Cut|Index|IndexAny|Count|Fields|EqualFold|ReplaceAll)\(")

hits = {}
for path in sorted(ROOT.rglob("*.go")):
    if path.name.endswith("_test.go"):
        continue
    src = path.read_text(encoding="utf-8")
    for call in CALL.finditer(src):
        tail = src[call.end() : call.end() + 200]
        # look at literals appearing before the closing paren of this call
        depth = 0
        segment = ""
        for ch in tail:
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            segment += ch
        for lit in LITERAL.finditer(segment):
            try:
                value = json.loads('"' + lit.group(1) + '"')
            except ValueError:
                continue
            if value in exact:
                hits.setdefault(value, set()).add(path.name)

for value in sorted(hits):
    print(repr(value), "->", exact[value], "|", ",".join(sorted(hits[value])))
print("count:", len(hits))
