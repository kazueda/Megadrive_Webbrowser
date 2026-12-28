# Megadrive_Webbrowser — Mega Drive + Mega EverDrive X7

実機メガドライブと Mega EverDrive X7 の組み合わせで動く Web ブラウザです。
ROM は表示と入力を担当し、Windows 上の Python ブリッジが
インターネット取得・HTML レイアウト変換・日本語（Shift_JIS）変換・
画像の VDP タイル変換を行います。

多くの方が実機と周辺機器を所有していないと思いますので、Webアプリを用意しました。
ダウンロードしたROMファイル[`[rom/md-browser-stage2-fix6.rom`]([rom/md-browser-stage2-fix6.rom](https://github.com/kazueda/BlastEm-EXT/raw/refs/heads/main/md-browser-stage2-fix10.rom)](https://github.com/kazueda/BlastEm-EXT/raw/refs/heads/main/md-browser-stage2-fix10.rom))、Webアプリの「Load ROM」を選択してください。
URLは、
https://kazueda.github.io/BlastEm-EXT/
です。

## ダウンロード

- ROM: [`rom/md-browser-stage2-fix6.rom`](rom/md-browser-stage2-fix6.rom)
  （82,427 バイト、SHA-256
  `197f5e192d354f9886a6d17e48fe2ccb7d9b94120dd64bb17ab3df1286325fca`）
- ブリッジ: [`bridge/md_pico_bridge.py`](bridge/md_pico_bridge.py)
- ソース: [`src/`](src/)

GitHub の Release にも同じ ROM を添付できます。

## 必要なもの

- メガドライブ実機
- Mega EverDrive X7（USB ポート付き。X5 は USB が無いため不可）
- Windows PC（インターネット接続あり）
- Python 3 + pyserial + Pillow（画像表示用）

  ```
  py -m pip install pyserial pillow
  ```

- コントローラ（CONTROL 1）と、URL 入力用の Saturn キーボード（ポート2）

## 使い方

1. ROM を EverDrive の SD カードへコピーします。
2. PC と EverDrive X7 を USB ケーブルで接続します。
   デバイスマネージャーで COM 番号を確認してください
   （開発機では COM9、FTDI `0403:6001` でした）。
3. ブリッジを起動します。

   リポジトリ直下で次を実行します（COM番号は自分の環境に合わせてください）。

   ```
   py bridge\md_pico_bridge.py --port COM9
   ```

   起動表示で **V12** と `Pillow OK` を確認してください。
   （ROM の about:home 画面のコマンドは `bridge/` フォルダ内で
   実行する場合の表記です。リポジトリ直下では上記の
   `bridge\` 付きで実行してください。）
4. メガドライブで ROM を起動します。画面右上が
   `LINK:ED V12` になれば接続成功です。
5. Saturn キーボードで URL を入力して Enter、または
   コントローラでカーソルを動かしてリンクをクリックします。

## 操作

| 操作 | 動作 |
|---|---|
| CONTROL 1 十字キー | カーソル移動 |
| A / B / C | 左 / 中 / 右クリック（A=リンクを開く、B=戻る） |
| Alt + 矢印 / Alt + Enter | カーソル移動 / 左クリック |
| Enter | URL を開く |
| Esc | URL 欄クリア |
| 上下キー・スクロール | ページスクロール |

日本語キーボード（JIS）配列に対応しています（`:` キー等）。

## 仕組み

```
メガドライブ (ROM) -- EverDrive X7 USB UART ($A130E3/$A130E4) -- PC
  VDP表示・日本語フォント内蔵          md_pico_bridge.py (V12)
  コントローラ/キーボード入力            fetch -> HTMLレイアウト変換
                                        -> Shift_JIS / 画像タイル変換
```

プロトコルは HELLO / GET / HDR / CHUNK（CRC16 + ACK/NAK 再送）/ END です。
旧ブリッジが動いていると ROM が `LINK:Vn OLD!` と表示して取得を拒否します。

## ソースからビルド

68000 向け gcc が必要です。`src/Makefile` の `TC`（ツールチェーンの
`bin` ディレクトリ）と `PREFIX` を環境に合わせて指定してください。

```
cd src
make TC=/path/to/toolchain/bin PREFIX=m68k-elf-
```

生成される `md-browser-stage2-fix6.rom` が `rom/` の ROM と
バイト一致することを確認済みです（開発環境:
crosstool-NG gcc 16.2.0、`m68k-macplus-uclinux-uclibc-` プレフィックス）。

ブリッジの自己テスト:

```
py bridge\md_pico_bridge.py --self-test
```

## 実機確認状況

- 表示・日本語表示・画像表示・リンク・戻る・
  コントローラ操作は実機で確認済みです。

## ライセンス

- 本体コードは MIT License です。詳細は [`LICENSE`](LICENSE)
  を参照してください。
- 日本語フォント Misaki Gothic は MIT License の対象外で、
  `src/MisakiFont-LICENSE.txt`
  （Copyright (C) 2002-2021 Num Kadoma）に従います。
