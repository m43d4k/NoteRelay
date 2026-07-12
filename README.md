# NoteRelay

- MIDIノートを macOS の MIDI 出力ポートへ送信する軽量なメニューバー常駐ツール。 
- BetterTouchTool（BTT）や Karabiner-Elements と組み合わせ、DAWの操作トリガーを増やすために作った。

## 📌 必要環境

- macOS
- Python 3.12 以上
- MIDI 出力ポート（IAC Driverなど）

---

## 📌 セットアップ

### 1. 依存ライブラリをインストールする

```sh
sh setup.sh
```

- リポジトリ内に `.venv` が作成され、依存ライブラリがインストールされる。
- Python 3.12 以上は事前にインストールしておくこと。

### 2. IAC Driver を使う場合は有効にする

1. macOSの「Audio MIDI 設定」を開く

   ![Audio MIDI 設定](docs/Audio_MIDI_Setup.png)

2. 「ウインドウ」→「MIDI スタジオを表示」を選ぶ

   ![MIDI スタジオを表示](docs/Show_MIDI_Studio.png)

3. 「IAC Driver」をダブルクリックする
4. 「装置はオンライン（Device is online）」を有効にし、適用

   ![IAC Driver を有効にする](docs/IAC_Driver_Enable.png)

### 3. MIDI 装置名とポート名を確認する

```sh
sh run.sh --list
```

出力例：

```text
IAC_Driver Bus1
Launchkey Mini MK4 25 MIDI In
Launchkey Mini MK4 25 DAW In
nanoKEY2 CTRL
```

### 4. `config.toml` を設定する 

リポジトリ直下の `config.toml` を編集する。 

```toml
[midi]
channel = 16 # 1〜16 で任意

[midi.device]
# name（文字列を含む）または regex（正規表現）のどちらか一方を指定
name = "IAC_Driver"
# regex = "IAC.*Driver"

[midi.port]
# name（文字列を含む）または regex（正規表現）のどちらか一方を指定
name = "Bus1"
# regex = "Bus\\s*0?1"
```

### 5. `config.toml` の内容が適切か確認する

```sh
sh run.sh --check
```

成功例：

```text
OK port="IAC_Driver Bus1" channel=16
```

---

## 📌 使い方

### 起動

```sh
sh run.sh
```

- 起動すると、macOSのメニューバーに `🎛 NoteRelay` が表示される
- すでに起動中の場合は、二重起動せずに終了する

### ノート送信

```sh
python3 /path/to/NoteRelay/send_note.py "A#-1"
```

- ノート名は `C4` や `C#4` の形式で指定する
- 有効範囲は `C-2` から `G8`

成功時：

```text
OK
```

失敗時：

```text
ERR <エラーコード>
``` 

### 終了

メニューバーの `🎛 NoteRelay` → `Quit` を選択する。

---

## 📌 利用例：Ableton Liveの設定

### 入力ポートの設定

1. Ableton Live の「環境設定」→「Link, Tempo & MIDI」を開く
2. Input Ports で使用する IAC Driver ポートの `Remote` を有効にする

   ![Ableton Live の MIDI ポート設定](docs/Ableton_MIDI.png)

### MIDI マッピング

1. Ableton Live の MIDI マップモードを有効にする
2. 操作を割り当てたい項目を選ぶ
3. NoteRelay を起動し、割り当てるノートを送信する
4. MIDI マップモードを終了する

![Ableton LiveのMIDIマッピング](docs/Ableton_MIDI_mapping.png)

---

## 📌 利用例：BetterTouchTool (BTT) から送信する

1. BTT でノート送信用のトリガーを作成する

   ![BTTのトリガー設定](docs/BTT_Trigger_Key_Sequence.png)

2. 「Execute Shell Script / Task」アクションを追加
3. `Script` 欄へノート送信コマンドを入力

```sh
python3 /path/to/NoteRelay/send_note.py "C#4"
```

![BTTのRun Shell Script設定](docs/BTT_Action_Run_Shell_Script.png)

---

## 📌 コマンド・リファレンス

### setup.sh

- `sh setup.sh`
  - リポジトリ内に `.venv` を作成し、依存ライブラリをインストールする
  - `uv` があれば `uv.lock`、なければ `requirements.lock` を使用する
  - Python本体と開発用依存はインストールしない

### run.sh

- `sh run.sh --list`
  - 利用可能なCoreMIDI出力ポートの表示名を一覧表示して終了する
- `sh run.sh --check`
  - `config.toml` を検証し、選択されるMIDI出力ポートの表示名とチャンネルを表示して終了する
- `sh run.sh`
  - NoteRelayを起動する（メニューバーに常駐）
  - UNIXドメインソケット `midi_trigger.sock` を作成し、メニューの `Quit` で終了する
  - すでに起動中の場合は二重起動せず、終了コード `0` で終了する
- ログはリポジトリ直下の `noterelay.log` に保存する
- 成功時または正常終了時は終了コード `0`、エラー時は `1` を返す

### send_note.py

- `python3 /path/to/NoteRelay/send_note.py "C#4"`
  - 引数としてMIDIノート名を1つ受け取り、起動中のNoteRelayへ送信を依頼する
  - 有効範囲は `C-2` から `G8`。黒鍵は `C#4` のようにシャープで指定する
  - 成功時は標準出力へ `OK` を表示し、終了コード `0` を返す
  - 失敗時は標準出力へ `ERR <エラーコード>` を表示し、終了コード `1` を返す
  - Python標準ライブラリだけで動作し、`.venv` の有効化を必要としない
  - `send_note.py` と同じディレクトリの `midi_trigger.sock` を使用する

---

## 📌 ライセンス
MIT License — 詳細は [LICENSE](./LICENSE) を参照。
