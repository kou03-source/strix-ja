"""Rewrite Strix's Go TUI sources with Japanese strings, ready for `go build`.

Usage: python patch_go.py <tui-source-dir> <output-dir>
Only string literals that exist in i18n/ja.json are replaced; everything else
(protocol keys, format verbs, styles) stays untouched.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEMORY = HERE.parent / "i18n" / "ja.json"
MARK = "\ue000{}\ue001"
GO_STR = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
GO_VERB = re.compile(r"%(?:\[[0-9]+\])?[-+# 0]*[0-9]*(?:\.[0-9]+)?[a-zA-Z%]")

# Literals the Go code compares or parses against; translating them would break
# diff rendering and image loading.
NEVER_TRANSLATE = {
    "*** Begin Patch",
    "*** End Patch",
    "*** Add File: ",
    "*** Delete File: ",
    "*** Update File: ",
    "Blocked by action approvals",
    "exceeded the allowed size",
    "image path ",
    "manifest path",
    "not a supported image",
    "unable to read image",
}


def key_and_verbs(value: str) -> tuple[str, list[str]]:
    verbs: list[str] = []
    pieces: list[str] = []
    pos = 0
    for match in GO_VERB.finditer(value):
        if match.group(0) == "%%":
            continue
        pieces.append(value[pos : match.start()])
        pieces.append(MARK.format(len(verbs)))
        verbs.append(match.group(0))
        pos = match.end()
    pieces.append(value[pos:])
    return "".join(pieces), verbs


def go_quote(text: str) -> str:
    out = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
    return f'"{out}"'


def main() -> None:
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    exact = json.loads(MEMORY.read_text(encoding="utf-8"))["exact"]
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*_test.go", "testdata"))

    replaced = 0
    files = 0
    for path in sorted(dst.rglob("*.go")):
        source = path.read_text(encoding="utf-8")
        changed = False

        def substitute(match: re.Match[str]) -> str:
            nonlocal replaced, changed
            raw = match.group(1)
            try:
                value = json.loads('"' + raw + '"')
            except ValueError:
                return match.group(0)
            key, verbs = key_and_verbs(value)
            if key in NEVER_TRANSLATE:
                return match.group(0)
            ja = exact.get(key)
            if ja is None:
                return match.group(0)
            for index, verb in enumerate(verbs):
                ja = ja.replace(MARK.format(index), verb)
            if "\ue000" in ja:
                return match.group(0)
            changed = True
            replaced += 1
            return go_quote(ja)

        new_source = GO_STR.sub(substitute, source)
        if changed:
            path.write_text(new_source, encoding="utf-8")
            files += 1
    print(f"replaced {replaced} literals in {files} files -> {dst}")


if __name__ == "__main__":
    main()
