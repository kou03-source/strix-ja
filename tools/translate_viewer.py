"""Translate the web viewer's UI strings with DeepL into i18n/ja-viewer.json."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import translate as T  # noqa: E402

ROOT = HERE.parent
STRINGS = HERE / "viewer_strings.json"
MEMORY = ROOT / "i18n" / "ja-viewer.json"

# Compared against runtime data / keyboard events, or diff markers: never translate.
NEVER = {"Enter", "Escape", "Tab", "Output:", "*** Begin Patch", "*** End Patch"}


def main() -> None:
    key = os.environ.get("DEEPL_API_KEY", "").strip()
    data = json.loads(STRINGS.read_text(encoding="utf-8"))
    memory = {"exact": {}}
    if MEMORY.exists():
        memory = json.loads(MEMORY.read_text(encoding="utf-8"))
    pending = [s for s in data["strings"] if s not in memory["exact"] and s not in NEVER]
    print(f"viewer strings: {len(data['strings'])}, pending: {len(pending)}")
    if not pending:
        return
    if not key:
        raise SystemExit("DEEPL_API_KEY is not set")

    def save() -> None:
        MEMORY.write_text(json.dumps(memory, ensure_ascii=False, indent=1), encoding="utf-8")

    batch_size = 40
    for start in range(0, len(pending), batch_size):
        batch = pending[start : start + batch_size]
        prepared = [T.protect(s) for s in batch]
        payload = [T.to_xml(p) for p, _ in prepared]
        results: list[str | None] = [None] * len(batch)
        try:
            raw = T.deepl_request(payload, key)
            for idx, (raw_text, (protected, kept)) in enumerate(zip(raw, prepared, strict=False)):
                results[idx] = T.restore(T.from_xml(raw_text), kept, T.template_markers(protected))
        except SystemExit:
            raise
        except Exception as exc:  # noqa: BLE001
            print("  batch failed:", exc)
        for idx, source in enumerate(batch):
            value = results[idx]
            if value is None:
                try:
                    value = T.translate_text(source, key)
                except Exception as exc:  # noqa: BLE001
                    print("  error:", exc)
                    value = None
            if value is not None:
                memory["exact"][source] = value
        save()
        print(f"  {min(start + batch_size, len(pending))}/{len(pending)}", flush=True)
        time.sleep(0.2)
    print("translated", len(memory["exact"]))


if __name__ == "__main__":
    main()
