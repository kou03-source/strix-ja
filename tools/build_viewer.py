"""Build the Japanese overlay of the Strix web viewer's prebuilt bundle.

Copies static/ into viewer-static/ (repo root) and replaces the English UI
strings with the translations in tools/viewer_ja.py (plus CLI memory for the
strings they share). Writes viewer.json with the Strix version it was built for.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import paths  # noqa: E402
import viewer_ja  # noqa: E402

STATIC = paths.SRC / "strix" / "interface" / "viewer" / "static"
OUT = ROOT / "viewer-static"
META = ROOT / "viewer.json"


def installed_version() -> str:
    from importlib.metadata import version

    return version("strix-agent")


def translations(strings: list[str]) -> dict[str, str]:
    cli = json.loads(paths.MEMORY.read_text(encoding="utf-8"))["exact"]
    result: dict[str, str] = {}
    for source in strings:
        if source in viewer_ja.NEVER:
            continue
        ja = viewer_ja.OVERRIDES.get(source) or viewer_ja.JA.get(source) or cli.get(source)
        if ja and ja != source:
            result[source] = ja
    return result


def js_literal(text: str, quote: str) -> str:
    body = text.replace("\\", "\\\\")
    if quote == '"':
        body = body.replace('"', '\\"')
    elif quote == "'":
        body = body.replace("'", "\\'")
    elif quote == "`":
        body = body.replace("`", "\\`").replace("${", "\\${")
    return quote + body + quote


def replace_all(js: str, mapping: dict[str, str]) -> tuple[str, int]:
    replaced = 0
    for source, ja in mapping.items():
        for variant, ja_variant in ((source, ja), (source + " ", ja), (" " + source, " " + ja)):
            for quote in ('"', "'", "`"):
                needle = js_literal(variant, quote)
                if needle in js:
                    count = js.count(needle)
                    js = js.replace(needle, js_literal(ja_variant, quote))
                    replaced += count
    return js, replaced


def main() -> None:
    strings = json.loads((HERE / "viewer_strings.json").read_text(encoding="utf-8"))["strings"]
    mapping = translations(strings)
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(STATIC, OUT)
    total = 0
    for asset in sorted((OUT / "assets").glob("*.js")):
        js = asset.read_text(encoding="utf-8")
        js, count = replace_all(js, mapping)
        asset.write_text(js, encoding="utf-8")
        total += count
        print(f"{asset.name}: replaced {count} literals")
    index = OUT / "index.html"
    html = index.read_text(encoding="utf-8")
    html = html.replace('<html lang="en">', '<html lang="ja">')
    html = html.replace("<title>Strix Results</title>", f"<title>{viewer_ja.JA['Strix Results']}</title>")
    index.write_text(html, encoding="utf-8")
    META.write_text(
        json.dumps(
            {
                "strix_version": installed_version(),
                "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "strings": len(mapping),
                "replacements": total,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"viewer overlay -> {OUT} ({len(mapping)} strings, {total} replacements)")


if __name__ == "__main__":
    main()
