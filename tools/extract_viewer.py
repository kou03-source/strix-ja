"""Extract translatable UI strings of the Strix web viewer.

The Vite frontend source (frontend/src/*.tsx) is the dictionary source; only
strings that also exist verbatim in the prebuilt bundle are kept, so runtime
code, library internals and syntax-highlighter tables are never touched.

Output: tools/viewer_strings.json  {"strings": [...], "missing": [...]}
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / ".strix-src" / "strix" / "interface" / "viewer" / "frontend" / "src"
STATIC = ROOT / ".strix-src" / "strix" / "interface" / "viewer" / "static"
OUT = Path(__file__).with_name("viewer_strings.json")

# double/single quoted strings and template literals without ${} interpolation
STR = re.compile(r'"((?:[^"\\\n]|\\.){1,400})"|\'((?:[^\'\\\n]|\\.){1,400})\'|`((?:[^`\\$]|\\.){1,400})`')
# JSX text: >text< on one line, or a text-only line inside JSX
JSX_TEXT = re.compile(r">([^<>{}]+)<")

CSS_WORDS = re.compile(
    r"\b(flex|grid|block|inline|hidden|absolute|relative|fixed|sticky|truncate|rounded|shadow|ring|"
    r"items-|justify-|gap-|space-|font-|leading-|tracking-|text-(xs|sm|base|lg|xl|2xl|3xl|left|right|center|wrap|ellipsis)|"
    r"bg-|border-|px-|py-|pt-|pb-|pl-|pr-|mx-|my-|mt-|mb-|ml-|mr-|w-|h-|min-|max-|z-|top-|left-|right-|"
    r"bottom-|inset-|opacity-|overflow-|whitespace-|cursor-|select-|transition|animate-|divide-|col-|row-|"
    r"aspect-|object-|fill-|stroke-|sr-only|backdrop-|hover:|focus:|dark:|group-|peer-|sm:|md-|lg:|xl:|2xl:|"
    r"from-|to-|via-|duration-|ease-|scale-|rotate-|translate-|origin-|blur|backdrop|outline-|decoration-|placeholder-)"
)
CODEISH = re.compile(r"[{}();=|&$\\`~^@#]|=>|\|\||&&|===|!==|\b(function|return|var|const|let|typeof|instanceof|new|this|null|undefined|true|false)\b")


def looks_like_class_list(text: str) -> bool:
    tokens = text.split()
    if not tokens:
        return False
    if not all(re.fullmatch(r"[a-z0-9:/\[\]#()._%!-]+", t) for t in tokens):
        return False
    return any(CSS_WORDS.search(t) for t in tokens)


def looks_human(text: str) -> bool:
    if not (2 <= len(text) <= 160):
        return False
    if not re.search(r"[A-Za-z]{2,}", text):
        return False
    if CODEISH.search(text) or looks_like_class_list(text):
        return False
    if text != text.strip():
        return False
    if " " in text:
        if re.search(r"[a-z][A-Z]", text.replace("Strix", "")):
            return False
        if text.startswith("-") or text.endswith("-"):
            return False
        return bool(re.search(r"[A-Za-z]{2,} [A-Za-z]", text))
    return bool(re.fullmatch(r"[A-Z][A-Za-z0-9'&/+-]{1,24}[.:!?]?", text))


def bundle_strings() -> set[str]:
    js = next((STATIC / "assets").glob("*.js"))
    src = js.read_text(encoding="utf-8")
    out: set[str] = set()
    for m in STR.finditer(src):
        value = next(g for g in m.groups() if g is not None)
        out.add(value)
    # also single words inside JSX children / attributes are quoted already above
    return out


def source_strings() -> set[str]:
    found: set[str] = set()
    for path in sorted(FRONTEND.rglob("*.tsx")) + sorted(FRONTEND.rglob("*.ts")):
        text = path.read_text(encoding="utf-8")
        for m in STR.finditer(text):
            value = next(g for g in m.groups() if g is not None)
            if looks_human(value):
                found.add(value)
        for m in JSX_TEXT.finditer(text):
            value = re.sub(r"\s+", " ", m.group(1)).strip()
            if looks_human(value):
                found.add(value)
    return found


def main() -> None:
    bundle = bundle_strings()
    source = source_strings()
    usable = sorted(source)
    missing = sorted(s for s in source if s not in bundle)
    OUT.write_text(
        json.dumps({"strings": usable, "missing": missing}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"source strings: {len(source)}, not found by scanner: {len(missing)}")


if __name__ == "__main__":
    main()
