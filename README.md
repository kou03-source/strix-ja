# strix-ja — Strix の日本語化レイヤー

[usestrix/strix](https://github.com/usestrix/strix)（オープンソースの AI ペンテストツール）の
CLI と対話メニュー（Go 製 TUI）を日本語化するためのパッチ層です。

- 本体パッケージ（`strix-agent`）には手を入れず、外側から実行時に文字列を置き換える方式
- 翻訳文は DeepL API で生成したものを `i18n/ja.json` にキャッシュ（キー不要でそのまま使えます）
- **アップデートしても日本語化が消えない**：再インストール後に `strix --update` を実行すると、
  新規文字列の再抽出→未翻訳分のみ DeepL で翻訳→Go TUI の再ビルドまでを自動で行います
- Windows (ARM64) / Git Bash + PowerShell・cmd を想定

## インストール

前提：git、[uv](https://docs.astral.sh/uv/)、ネットワーク接続。

```bash
git clone https://github.com/kou03-source/strix-ja.git
cd strix-ja
python install.py
```

`install.py` が行うこと：

1. Python 3.12 (x86_64) を `./.python` に用意
2. `./.venv` を作成し、`usestrix/strix` を clone して `strix-agent` をインストール
3. Go ツールチェーンがなければ `./.go` にダウンロード
4. Go TUI のソースに日本語文字列を埋め込んでビルド → `./bin/strix-tui.exe`
5. `~/.local/bin` に `strix` / `strix.cmd` / `strix-ja-update` を配置

インストール後は普通に `strix --help` で日本語のヘルプが表示されます。

## 使い方

```bash
strix                # 日本語化された Strix（対話メニューも日本語）
strix --help         # 日本語ヘルプ
strix --update       # 本体を更新して日本語化を再適用（新規文字列は DEEPL_API_KEY があれば翻訳）
strix-ja-update      # 同上（ランチャー直接）
```

アップデート時に新しい UI 文字列も翻訳したい場合は、DeepL のキーを環境変数で渡してください：

```bash
export DEEPL_API_KEY="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx:fx"   # Free プランのキー
strix --update
```

キーは保存されません（環境変数からのみ読みます）。キーなしで実行した場合、新しい文字列は
英語のまま表示され、既存の翻訳はそのまま使われます。

## 仕組み

```
strix (ランチャー: ~/.local/bin/strix)
  └─ python -m strixja.run
       1. patches.install()  … 実行時パッチを適用
       2. strix.interface.main.main()  … 本体を起動
```

パッチの当て先：

| 対象 | 方法 |
|---|---|
| CLI の help / エラー / 説明文 | `argparse` の `help`・`description`・`epilog` と内部メッセージを置換。日本語の折り返しは全角幅を考慮 |
| rich の出力（パネル・ライブ表示など） | `rich.text.Text.append/__init__` と `Console.print` / `Live.update` をフック |
| 対話 TUI の動的テキスト | TUI バックエンドが IPC へ送る JSON を送信直前に置換 |
| 対話 TUI の固定ラベル | Go ソースの文字列リテラルを日本語化して再ビルドした `bin/strix-tui.exe` を使用 |
| Web ビューア（`strix view`）の UI | ビルド済み JS バンドルの文字列を日本語化した `viewer-static/` を `bundle_dir()` 差し替えで配信 |
| `strix --update` | このリポジトリの `tools/update.py` に差し替え |

翻訳は「既知の文字列（またはプレースホルダ付きテンプレート）に一致したときだけ」置換するため、
未知の文字列（エージェントの出力や LLM の応答など）はそのまま英語で表示されます。

Go TUI バイナリは `bin/tui.json` にビルド時の Strix バージョンを記録しており、Strix 本体が
新しくなって TUI が未再ビルドの間は自動的に純正バイナリへフォールバックします（プロトコル不一致対策）。

## ディレクトリ構成

```
strixja/            実行時パッチ層（ランチャーから読み込む）
  run.py            エントリポイント
  patches.py        argparse / rich / builtins / TUI ワイヤー / Go バイナリ選択 / ビューア差し替え
  store.py          翻訳メモリの読み込みと照合（完全一致＋テンプレート）
  tui_binary.py     日本語版 Go TUI を使うかどうかの判定
  viewer_bundle.py  日本語版 Web ビューアを使うかどうかの判定
i18n/ja.json        翻訳メモリ（CLI / TUI、英語 → 日本語）
i18n/ja-viewer.json Web ビューアの翻訳メモリ（任意）
viewer-static/      Web ビューアの日本語版バンドル（build_viewer.py が生成）
tools/
  extract.py        Strix ソースから UI 文字列を抽出
  translate.py      DeepL API で翻訳（キャッシュ済みはスキップ）
  patch_go.py       Go TUI ソースの文字列リテラルを日本語に置換
  build_tui.py      置換済みソースを go build して bin/strix-tui.exe に配置
  extract_viewer.py Web ビューアのソースから UI 文字列を抽出
  viewer_ja.py      Web ビューアの日本語訳（手書き）
  build_viewer.py   JS バンドルを置換して viewer-static/ に配置
  prune.py          不要になった翻訳メモリの削除
  update.py         更新＋日本語化の再適用（strix --update の中身）
  paths.py          リポジトリ内パスの共通定義
  check_go_refs.py  Go 側で比較に使われている文字列の検出（誤置換防止）
  check_viewer_refs.py ビューア文字列の表示コンテキスト判定
  tui_preview.py    Docker なしで TUI だけ起動する確認用スクリプト
install.py          セットアップスクリプト
```

## 制限事項

- CLI / TUI の翻訳は DeepL による機械翻訳、Web ビューアの翻訳は手書きです。セキュリティ用語の訳は文脈に合わせて調整してください。
- エージェントの出力（LLM が生成した文章）は翻訳対象外です（英語のまま）。
- `strix cloud` の JSON 出力は機械可読データのため英語のままです。
- スキャン実行には Docker が必要です（このリポジトリは UI の日本語化のみを担当）。
- Windows ARM64 前提でビルドしています（Go のビルド対象は windows/arm64 固定）。
- ビューアの日本語化はビルド済み JS バンドルの文字列置換なので、Strix 本体のアップデートで
  文字列が変わった場合は `strix --update` で再生成してください（未再生成の間は英語版にフォールバック）。

## ライセンス / 帰属

- このリポジトリのコードは MIT License。
- 翻訳対象の Strix 本体は [usestrix/strix](https://github.com/usestrix/strix)（Apache License 2.0）です。
  `i18n/ja.json` の文字列は Strix の UI 文字列を DeepL API で翻訳した派生物です。
