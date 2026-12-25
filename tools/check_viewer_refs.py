"""Classify viewer strings: which ones actually appear in display contexts in the bundle?

A string that only shows up in code/data (library tables, comparisons) is never
translated even if the frontend source mentions it.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / ".strix-src" / "strix" / "interface" / "viewer" / "static" / "assets"
STRINGS = Path(__file__).with_name("viewer_strings.json")

UI_PREFIX = re.compile(
    r"(?:children|label|description|title|placeholder|alt|text|message|subtitle|tooltip|"
    r'"aria-label"|aria-label|ariaLabel|aria-description|heading|hint|summary)\s*:\s*$'
)
TERNARY = re.compile(r"[?:]\s*$")


def classify(js: str, value: str) -> str:
    """Return 'ui' when at least one occurrence sits in a display context."""
    forms = {json.dumps(value), json.dumps(value + " "), json.dumps(" " + value)}
    hits = 0
    for form in forms:
        for m in re.finditer(re.escape(form), js):
            hits += 1
            before = js[max(0, m.start() - 60) : m.start()]
            if UI_PREFIX.search(before) or TERNARY.search(before):
                return "ui"
    return "ui" if hits and False else ("nonui" if hits else "absent")


def main() -> None:
    js = next(BUNDLE.glob("*.js")).read_text(encoding="utf-8")
    data = json.loads(STRINGS.read_text(encoding="utf-8"))
    report = {}
    for value in data["strings"]:
        report[value] = classify(js, value)
    nonui = [k for k, v in report.items() if v != "ui"]
    print("ui:", sum(1 for v in report.values() if v == "ui"), "non-ui:", len(nonui))
    for k in nonui:
        print("  skip:", repr(k))
    Path(__file__).with_name("viewer_contexts.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
