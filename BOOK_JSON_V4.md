# v4 入稿契約案

v0.9 ｜ 2026-12-17 ｜ 選定用・本番未適用


旧JSON_ARCHITECTURE.md の v3 は読取経路ごと維持。新形式も一冊一ファイル。v3の共通書誌、章・篇・本文部品、出典と画像を再使用する。以下はv4だけの差分であり、現在の検証器には渡さない。

- schema_version は整数4。Book.template は下表の八つのいずれか。Item.template は任意で同じ列挙値、なければ本から継承。旧splitはv4で禁止する。
- Book.front は必須オブジェクト。preface は必須。Book.back も必須。afterword と colophon が必須。preface と afterword は {title,blocks}、題は非空文字列、本文はv3 Blockの非空配列。colophon は {label,text} の非空配列、双方非空文字列、label一意。back.blurb は任意の非空文字列。表紙は既存cover、本扉は書誌、目次は章と篇から自動生成。章扉はChapter.titleを使用。資料はあとがきの後、奥付の前。
- Item.layout は必須。mode は下表、cut は前半に入れる部品の個数。revealとspreadで整数1〜blocks.length−1、singleとflowでは禁止。part_titles は二面のときだけ任意の非空文字列二つ。各面の本文前に一度置く。指定がなければ篇題を先頭に一度だけ置く。柱に後半の答えを入れない。
- 新規キーはここに挙げたものだけ。本文に装飾タグ、座標、空行による改頁、フォント指定を許可しない。制作記録は分離。任意の空データは捨てずに入力エラーにする。

| template | mode | 追加条件 |
|---|---|---|
| qa、reversal、satire、story | reveal | 先と後に本文が一つ以上 |
| rank | reveal | 前半にlabelが三流、二流の部品を順に一つずつ。後半先頭に一流 |
| compare | spread | part_titles必須、左右を同名にしない |
| visual | spread | 前半にfigureかtableを一つ以上。altまたは表題を検査 |
| essay | single、flow | 面分割不可。flowは自然改頁を許す |

## 構造を示す最小例

```json
{"schema_version":4,"id":"sample-switch","version":"1.0.0","title":"試し読み","author":"荒木書店","category":"随筆","language":"ja","template":"qa","cover":{"palette":"paper"},"front":{"preface":{"title":"はじめに","blocks":[{"type":"p","text":"昼飯の前に会議が始まった。"}]}},"chapters":[{"id":"c1","title":"時間","items":[{"id":"u1","title":"昼の鐘","layout":{"mode":"reveal","cut":1},"blocks":[{"type":"p","text":"最後の質問をやめたのは誰か。"},{"type":"p","text":"私だ。うどんが延びる。"}]}]}],"back":{"afterword":{"title":"おわりに","blocks":[{"type":"p","text":"食堂もまた、行列だった。"}]},"colophon":[{"label":"発行","text":"荒木書店"}]}}
```

旧flowはessayのflow相当、旧turnはrevealの候補、旧compareはspreadの候補。旧turnから問答か物語かを推測しない。無指定の旧版はv3のまま。前書きや奥付が欠ける旧書への自動加筆、既刊の無断変換は禁止。
