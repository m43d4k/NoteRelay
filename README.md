# NoteRelay

NoteRelayは、BetterTouchToolなどから受け取ったノート名をMIDIノートへ変換し、Ableton Liveの操作トリガーとして送信するmacOS専用のメニューバー常駐ツールです。

## 必要環境

- macOS
- Python 3.12.x
- `uv`
- 有効なCoreMIDI出力（IAC Driverなど）

## セットアップ

依存関係はリポジトリ内の `.venv` へインストールします。

```sh
uv sync
```

リポジトリ直下の `config.toml` でMIDI出力を指定します。

```toml
[midi]
channel = 16

[midi.device]
name = "IAC_Driver"

[midi.port]
name = "Bus1"
```

`name` の代わりに `regex` を指定することもできます。各セクションでは、`name` と `regex` のどちらか一方だけを使用してください。

## 確認

```sh
./run.sh --list
./run.sh --check
```

- `--list` は利用可能なMIDI出力ポートを表示します
- `--check` は設定を検証し、選択されるポートとチャンネルを表示します

## 起動と終了

```sh
./run.sh
```

起動中はメニューバーにNoteRelayが表示されます。終了するときはメニューバーの `Quit` を選択します。

## MIDIノートの送信

`send_note.py` は標準ライブラリだけで動作します。

```sh
python3 /path/to/NoteRelay/send_note.py "A#-1"
```

成功時は `OK` と終了コード `0`、失敗時は `ERR <エラーコード>` と終了コード `1` を返します。

## テスト

```sh
.venv/bin/python -m pytest
```

詳細な要件は [SPEC.md](./SPEC.md) を参照してください。
