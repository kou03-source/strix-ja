"""Monkeypatches that render Strix's CLI and menus in Japanese.

Everything here runs from a launcher that sits *outside* the installed
``strix-agent`` package, so reinstalling or upgrading Strix keeps the
localization in place. Unknown strings fall through untranslated.
"""

from __future__ import annotations

import builtins
import unicodedata
from typing import Any

from .store import Catalog, get_catalog

# argparse's own strings live in the stdlib, so they are not in the extracted memory.
ARGPARSE_SUPPLEMENT = {
    "usage: ": "使い方: ",
    "positional arguments": "位置引数",
    "options": "オプション",
    "optional arguments": "オプション",
    "show this help message and exit": "このヘルプメッセージを表示して終了",
    "show program's version number and exit": "プログラムのバージョン番号を表示して終了",
    "the following arguments are required: %s": "次の引数が必要です: %s",
    "unrecognized arguments: %s": "認識できない引数: %s",
    "argument %(argument_name)s: %(message)s": "引数 %(argument_name)s: %(message)s",
    "invalid choice: %(value)r (choose from %(choices)s)": (
        "不正な選択: %(value)r（%(choices)s から選んでください）"
    ),
    "expected one argument": "引数が 1 つ必要です",
    "expected at most one argument": "引数は最大 1 つです",
    "expected at least one argument": "引数が少なくとも 1 つ必要です",
    "ignored explicit argument %r": "明示的な引数 %r を無視しました",
    "ambiguous option: %(option)s could match %(matches)s": (
        "あいまいなオプション: %(option)s は %(matches)s に一致します"
    ),
    "invalid %(type)s value: %(value)r": "不正な %(type)s 値: %(value)r",
    "%(prog)s: error: %(message)s\n": "%(prog)s: エラー: %(message)s\n",
    "error: %(message)s": "エラー: %(message)s",
}


def _cell_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def _wrap_cjk(text: str, width: int) -> list[str]:
    """Wrap Japanese text by display cells, keeping ASCII words intact."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        units: list[str] = []
        buffer = ""
        for ch in paragraph:
            if ch == " ":
                units.append(buffer + " ")
                buffer = ""
            elif ch.isascii() and (ch.isalnum() or ch in "-_./:[]<>()'\"=+@#%&*?!,"):
                buffer += ch
            else:
                if buffer:
                    units.append(buffer)
                    buffer = ""
                units.append(ch)
        if buffer:
            units.append(buffer)
        current = ""
        cells = 0
        for unit in units:
            unit_width = _cell_width(unit)
            if cells + unit_width > width and current:
                lines.append(current.rstrip())
                current = ""
                cells = 0
                if unit == " ":
                    continue
            if unit_width > width:
                for ch in unit:
                    ch_width = _cell_width(ch)
                    if cells + ch_width > width and current:
                        lines.append(current.rstrip())
                        current = ""
                        cells = 0
                    current += ch
                    cells += ch_width
                continue
            current += unit
            cells += unit_width
        lines.append(current.rstrip())
    return lines


def _install(cat: Catalog) -> None:
    import argparse

    # ---------------------------------------------------------------- rich
    from rich.console import Console
    from rich.live import Live
    from rich.text import Text

    original_text_append = Text.append

    def text_append(self: Text, text: str, style: Any = None, *args: Any, **kwargs: Any) -> Any:
        if isinstance(text, str) and text:
            text = cat.tr(text)
        return original_text_append(self, text, style, *args, **kwargs)

    Text.append = text_append  # type: ignore[method-assign]

    original_text_init = Text.__init__

    def text_init(self: Text, text: str = "", style: Any = "", *args: Any, **kwargs: Any) -> None:
        spans = kwargs.get("spans")
        if isinstance(text, str) and text and not spans and len(args) < 6:
            text = cat.tr(text)
        original_text_init(self, text, style, *args, **kwargs)

    Text.__init__ = text_init  # type: ignore[method-assign]

    original_print = Console.print

    def console_print(self: Console, *objects: Any, **kwargs: Any) -> Any:
        translated = tuple(cat.tr(obj) if isinstance(obj, str) else obj for obj in objects)
        return original_print(self, *translated, **kwargs)

    Console.print = console_print  # type: ignore[method-assign]

    original_live_update = Live.update

    def live_update(self: Live, renderable: Any = None, *, refresh: bool = False) -> None:
        if isinstance(renderable, str):
            renderable = cat.tr(renderable)
        original_live_update(self, renderable, refresh=refresh)

    Live.update = live_update  # type: ignore[method-assign]

    # ------------------------------------------------------------- argparse
    original_add_argument = argparse.ArgumentParser.add_argument

    def add_argument(self: argparse.ArgumentParser, *args: Any, **kwargs: Any) -> Any:
        for field in ("help", "metavar"):
            value = kwargs.get(field)
            if isinstance(value, str) and value and field == "help":
                kwargs[field] = cat.tr(value)
        return original_add_argument(self, *args, **kwargs)

    argparse.ArgumentParser.add_argument = add_argument  # type: ignore[method-assign]

    original_parser_init = argparse.ArgumentParser.__init__

    def parser_init(self: argparse.ArgumentParser, *args: Any, **kwargs: Any) -> None:
        for field in ("description", "epilog"):
            value = kwargs.get(field)
            if isinstance(value, str) and value:
                kwargs[field] = cat.tr(value)
        original_parser_init(self, *args, **kwargs)

    argparse.ArgumentParser.__init__ = parser_init  # type: ignore[method-assign]

    original_add_group = argparse.ArgumentParser.add_argument_group

    def add_argument_group(self: argparse.ArgumentParser, *args: Any, **kwargs: Any) -> Any:
        for field in ("title", "description"):
            value = kwargs.get(field)
            if isinstance(value, str) and value:
                kwargs[field] = cat.tr(value)
        return original_add_group(self, *args, **kwargs)

    argparse.ArgumentParser.add_argument_group = add_argument_group  # type: ignore[method-assign]

    original_split_lines = argparse.HelpFormatter._split_lines

    def split_lines(self: argparse.HelpFormatter, text: str, width: int) -> list[str]:
        if text and any(ord(ch) > 0x2E7F for ch in text):
            return _wrap_cjk(text, max(20, width))
        return original_split_lines(self, text, width)

    argparse.HelpFormatter._split_lines = split_lines  # type: ignore[method-assign]

    def argparse_gettext(message: str) -> str:
        translated = ARGPARSE_SUPPLEMENT.get(message)
        if translated is None:
            translated = cat.tr(message)
        return translated

    argparse._ = argparse_gettext  # type: ignore[attr-defined]

    original_error = argparse.ArgumentParser.error

    def parser_error(self: argparse.ArgumentParser, message: str) -> Any:
        return original_error(self, cat.tr_phrases(cat.tr(message)))

    argparse.ArgumentParser.error = parser_error  # type: ignore[method-assign]

    # ------------------------------------------------------------ builtins
    original_builtin_print = builtins.print

    def patched_print(*args: Any, **kwargs: Any) -> Any:
        new_args = tuple(cat.tr(a) if isinstance(a, str) else a for a in args)
        return original_builtin_print(*new_args, **kwargs)

    builtins.print = patched_print  # type: ignore[assignment]

    original_input = builtins.input

    def patched_input(prompt: str = "") -> str:
        return original_input(cat.tr(prompt) if isinstance(prompt, str) else prompt)

    builtins.input = patched_input  # type: ignore[assignment]

    # ----------------------------------------------------- TUI wire (Python)
    try:
        from strix.interface.tui.backend import server as tui_server
    except Exception:  # pragma: no cover - older/newer layouts
        tui_server = None  # type: ignore[assignment]
    if tui_server is not None:
        original_sanitize = tui_server.TuiBackendServer._sanitize_wire_value

        def translate_wire(cls: Any, value: Any) -> Any:
            return _translate_tree(cat, original_sanitize.__func__(cls, value))

        tui_server.TuiBackendServer._sanitize_wire_value = classmethod(translate_wire)  # type: ignore[assignment]

    # ------------------------------------------- web viewer bundle selection
    try:
        from strix.interface.viewer import server as viewer_server
    except Exception:  # pragma: no cover
        viewer_server = None  # type: ignore[assignment]
    if viewer_server is not None:
        from .viewer_bundle import localized_viewer_dir

        original_bundle_dir = viewer_server.bundle_dir

        def bundle_dir() -> Any:
            localized = localized_viewer_dir()
            if localized is not None:
                return localized
            return original_bundle_dir()

        viewer_server.bundle_dir = bundle_dir  # type: ignore[assignment]

    # ------------------------------------------- Go TUI binary selection
    try:
        from strix.interface.tui import runtime as tui_runtime
    except Exception:  # pragma: no cover
        tui_runtime = None  # type: ignore[assignment]
    if tui_runtime is not None:
        from .tui_binary import localized_tui_command

        original_binary_command = tui_runtime.GoTuiRuntime.binary_command

        def binary_command() -> list[str]:
            localized = localized_tui_command()
            if localized is not None:
                return localized
            return original_binary_command()

        tui_runtime.GoTuiRuntime.binary_command = staticmethod(binary_command)  # type: ignore[assignment]


def _translate_tree(cat: Catalog, value: Any) -> Any:
    if isinstance(value, str):
        return cat.tr(value)
    if isinstance(value, list):
        return [_translate_tree(cat, item) for item in value]
    if isinstance(value, dict):
        return {key: _translate_tree(cat, item) for key, item in value.items()}
    return value


_installed = False


def install() -> bool:
    global _installed
    if _installed:
        return True
    cat = get_catalog()
    if cat is None:
        return False
    _install(cat)
    _installed = True
    return True
