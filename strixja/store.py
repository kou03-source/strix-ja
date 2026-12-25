"""Translation memory loader and lookup for the Strix Japanese UI layer."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEMORY = ROOT / "i18n" / "ja.json"
MARK_RE = re.compile("\ue000(\\d+)\ue001")


class Catalog:
    """Exact-match plus placeholder-template lookup over ja.json."""

    def __init__(self, exact: dict[str, str]) -> None:
        self.exact = exact
        self.templates: dict[str, list[tuple[re.Pattern[str], str]]] = {}
        self.cache: dict[str, str] = {}
        for key, value in exact.items():
            if "\ue000" not in key or "\ue000" not in value:
                continue
            parts = MARK_RE.split(key)
            literals = parts[0::2]
            pieces: list[str] = []
            for index, literal in enumerate(literals):
                pieces.append(re.escape(literal))
                if index < len(literals) - 1:
                    pieces.append("(.+?)")
            pattern = re.compile("^" + "".join(pieces) + "$", re.S)
            bucket = literals[0][:4] if len(literals[0]) >= 4 else ""
            self.templates.setdefault(bucket, []).append((pattern, value))

    def tr(self, text: str) -> str:
        if not isinstance(text, str) or len(text) < 2 or "\ue000" in text:
            return text
        if "\n" in text and text not in self.exact:
            # multi-line blocks (help texts, epilogs) translate line by line
            cached = self.cache.get(text)
            if cached is not None:
                return cached
            lines = text.split("\n")
            out = "\n".join(self.tr(line) if line.strip() else line for line in lines)
            self.cache[text] = out
            return out
        hit = self.exact.get(text)
        if hit is not None:
            return hit
        cached = self.cache.get(text)
        if cached is not None:
            return cached
        if len(text) > 600 or not any("a" <= ch <= "z" or "A" <= ch <= "Z" for ch in text):
            self.cache[text] = text
            return text
        result = text
        found = False
        for bucket in (text[:4], ""):
            for pattern, template in self.templates.get(bucket, ()):
                match = pattern.match(text)
                if match is None:
                    continue
                out = template
                for index, group in enumerate(match.groups()):
                    out = out.replace(f"\ue000{index}\ue001", group)
                result = MARK_RE.sub("", out)
                found = True
                break
            if found:
                break
        self.cache[text] = result
        return result

    def tr_phrases(self, text: str) -> str:
        """Translate known phrases embedded in a larger untranslated message."""
        if not text:
            return text
        out = text
        for key, value in self.exact.items():
            if len(key) >= 12 and "\ue000" not in key and " " in key and key in out:
                out = out.replace(key, value)
        return out


_catalog: Catalog | None = None


def get_catalog(reload: bool = False) -> Catalog | None:
    global _catalog
    if _catalog is not None and not reload:
        return _catalog
    if not MEMORY.is_file():
        return None
    try:
        data = json.loads(MEMORY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    exact = {k: v for k, v in data.get("exact", {}).items() if isinstance(v, str) and v}
    _catalog = Catalog(exact)
    return _catalog
