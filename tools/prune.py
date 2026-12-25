"""Drop translation-memory entries whose source string no longer exists."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main() -> None:
    strings = json.loads((HERE / "strings.json").read_text(encoding="utf-8"))
    keys = {item["key"] for items in strings.values() for item in items}
    memory_path = ROOT / "i18n" / "ja.json"
    memory = json.loads(memory_path.read_text(encoding="utf-8"))
    before = len(memory["exact"])
    memory["exact"] = {k: v for k, v in memory["exact"].items() if k in keys}
    memory_path.write_text(json.dumps(memory, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"memory: {before} -> {len(memory['exact'])} entries ({len(keys)} live strings)")


if __name__ == "__main__":
    main()
