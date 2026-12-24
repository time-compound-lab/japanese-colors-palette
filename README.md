# 『デザイナーのための日本の伝統色』のコード

HEX・RGB・CMYKつきの和色250色、季節の配色、色弱でも見分けられる組み合わせ

Time & Compound Lab の本『デザイナーのための日本の伝統色』（アキ・デュショール）に載っているコードの全部です。

## 手に入れ方

- 緑の「Code」ボタン →「Download ZIP」で、まとめて手に入ります。
- git を使うなら：`git clone https://github.com/time-compound-lab/japanese-colors-palette.git`

## 動かし方

必要なもの：データを使うだけなら、何も要りません。`shiraberu.py` は Python 3.8 以上で動きます（標準ライブラリだけ）

例：

```
python3 shiraberu.py ECE8E1 6E6F44 DB8A8D 313131   # 地・主・添え・文字の四色を検査する
```

## フォルダ

`data/` に、和色 250 色（`wairo250`）と配色カード 72 枚（`haishoku72`）のデータがあります。`.ase` は Illustrator と Photoshop のスウォッチ、`.csv` は表計算、`.json` はプログラム、`.css` はウェブ用です。`shiraberu.py` は四つの色の検査、`wairo.py` はその計算の中身です。

## 使ってよい範囲

MIT ライセンスです。自由に写し、直し、使ってください。
