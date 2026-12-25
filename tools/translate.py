"""Translate extracted Strix UI strings to Japanese with the DeepL API.

Usage:  python translate.py [--dry]
Reads  tools/strings.json, merges into i18n/ja.json (translation memory).
Already-translated keys are never re-sent, so updates only cost new strings.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STRINGS = HERE / "strings.json"
MEMORY = ROOT / "i18n" / "ja.json"
MARK = "\ue000{}\ue001"
MARK_RE = re.compile(r"\ue000(\d+)\ue001")
API_URL = "https://api-free.deepl.com/v2/translate"
CONTEXT = (
    "User interface text of Strix, a command-line AI penetration testing tool. "
    "Keep it short and natural for a terminal UI. Do not translate product names, "
    "command names, flags, file paths or URLs."
)

PROTECT_PATTERNS = [
    re.compile(r"\[/?[a-zA-Z#][^\[\]\n]{0,60}\]"),  # rich markup [bold]
    re.compile(r"\[/\]"),  # rich closing tag
    re.compile(r"%[-+# 0-9.]*[a-zA-Z%]"),  # printf verbs
    re.compile(r"\{[A-Za-z_][\w.\[\]!:'\", ]{0,60}\}"),  # {name} style fields
    re.compile(r"https?://[^\s\]]+"),  # urls
    re.compile(r"`[^`\n]+`"),  # inline code
    re.compile(r" {2,}"),  # column alignment
]

# protect() markers live in their own id range so they never collide with the
# \ue000N\ue001 placeholders that template keys already carry.
PROTECT_BASE = 1000


def protect(text: str) -> tuple[str, list[str]]:
    """Replace markup / placeholders / code spans with numbered markers."""
    kept: list[str] = []

    def stash(match: re.Match[str]) -> str:
        kept.append(match.group(0))
        return MARK.format(PROTECT_BASE + len(kept) - 1)

    out = text
    # Command lines must stay runnable: keep `strix ...` verbatim and only
    # translate a trailing description (two or more spaces) or `# comment`.
    cmd = re.match(r"^(\s*strix\s+[-\w][^\n]*?)(\s{2,})(\S.*)$", text)
    if cmd:
        kept.append(cmd.group(1) + cmd.group(2))
        head = MARK.format(PROTECT_BASE + len(kept) - 1)
        tail, tail_kept = protect(cmd.group(3))
        base = PROTECT_BASE + len(kept)
        for index, item in enumerate(tail_kept):
            tail = tail.replace(MARK.format(PROTECT_BASE + index), MARK.format(base + index))
        kept.extend(tail_kept)
        return head + tail, kept
    if re.match(r"^\s*strix\s+[-\w]", text):
        kept.append(text)
        return MARK.format(PROTECT_BASE + len(kept) - 1), kept
    for pattern in PROTECT_PATTERNS:
        out = pattern.sub(stash, out)
    return out, kept


def to_xml(text: str) -> str:
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return MARK_RE.sub(lambda m: f'<x id="{m.group(1)}"/>', escaped)


def from_xml(text: str) -> str:
    text = re.sub(r'<x\s+id="(\d+)"\s*/?>', lambda m: MARK.format(m.group(1)), text)
    text = re.sub(r"</x>", "", text)
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def restore(text: str, kept: list[str], template_count: int) -> str | None:
    """Put protected spans back; None when the API dropped or duplicated one."""
    found = [int(m.group(1)) for m in MARK_RE.finditer(text)]
    protected = sorted(i for i in found if i >= PROTECT_BASE)
    template = sorted(i for i in found if i < PROTECT_BASE)
    if protected != list(range(PROTECT_BASE, PROTECT_BASE + len(kept))):
        return None
    if template != list(range(template_count)):
        return None

    def put_back(match: re.Match[str]) -> str:
        index = int(match.group(1))
        return kept[index - PROTECT_BASE] if index >= PROTECT_BASE else match.group(0)

    return MARK_RE.sub(put_back, text)


def template_markers(text: str) -> int:
    return len([m for m in MARK_RE.finditer(text) if int(m.group(1)) < PROTECT_BASE])


def deepl_request(texts: list[str], key: str) -> list[str]:
    body = {
        "text": texts,
        "target_lang": "JA",
        "source_lang": "EN",
        "context": CONTEXT,
        "tag_handling": "xml",
        "ignore_tags": ["x"],
        "preserve_formatting": True,
    }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"DeepL-Auth-Key {key}", "Content-Type": "application/json"},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
            return [item["text"] for item in payload["translations"]]
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            if exc.code in (429, 456, 500, 503) and attempt < 3:
                time.sleep(2 + attempt * 3)
                continue
            raise SystemExit(f"DeepL error {exc.code}: {detail}") from exc
    raise SystemExit("DeepL request failed")


def translate_text(text: str, key: str) -> str | None:
    protected, kept = protect(text)
    xml = to_xml(protected)
    result = deepl_request([xml], key)[0]
    return restore(from_xml(result), kept, template_markers(protected))


def main() -> None:
    key = os.environ.get("DEEPL_API_KEY", "").strip()
    dry = "--dry" in sys.argv
    data = json.loads(STRINGS.read_text(encoding="utf-8"))
    memory = {"exact": {}, "templates": {}}
    if MEMORY.exists():
        memory = json.loads(MEMORY.read_text(encoding="utf-8"))
    memory.setdefault("exact", {})
    memory.setdefault("templates", {})

    pending: list[tuple[str, str]] = []  # (key, source)
    for items in data.values():
        for item in items:
            if item["key"] not in memory["exact"]:
                pending.append((item["key"], item["text"]))

    chars = sum(len(src) for _, src in pending)
    print(f"pending: {len(pending)} strings, {chars} chars")
    if dry or not pending:
        return
    if not key:
        raise SystemExit("DEEPL_API_KEY is not set")

    done = 0
    failed: list[str] = []
    batch_size = 40

    def save() -> None:
        MEMORY.write_text(json.dumps(memory, ensure_ascii=False, indent=1), encoding="utf-8")

    for start in range(0, len(pending), batch_size):
        batch = pending[start : start + batch_size]
        prepared = [protect(src) for _, src in batch]
        payload = [to_xml(p) for p, _ in prepared]
        results: list[str | None] = [None] * len(batch)
        try:
            raw = deepl_request(payload, key)
            for idx, (raw_text, (protected, kept)) in enumerate(zip(raw, prepared, strict=False)):
                results[idx] = restore(from_xml(raw_text), kept, template_markers(protected))
        except SystemExit:
            raise
        except Exception as exc:  # noqa: BLE001
            print("  batch failed, retrying one by one:", exc)
        for idx, (key_, source) in enumerate(batch):
            value = results[idx]
            if value is None:
                # single retry without batching
                try:
                    value = translate_text(source, key)
                except SystemExit:
                    raise
                except Exception as exc:  # noqa: BLE001
                    print("  error:", exc)
                    value = None
            if value is None:
                failed.append(key_)
                continue
            memory["exact"][key_] = value
            done += 1
        save()
        print(f"  {done}/{len(pending)}", flush=True)
        time.sleep(0.3)
    save()
    print(f"translated {done}, failed {len(failed)}")
    if failed:
        (HERE / "failed.txt").write_text("\n".join(failed), encoding="utf-8")


if __name__ == "__main__":
    main()
