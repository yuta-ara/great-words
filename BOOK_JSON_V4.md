# 一冊一JSON 入稿規則 v4.0

2026-12-17 ｜ 確定・実装済み。新刊の入稿形式は本書と [スキーマ](schemas/book-v4.schema.json) を優先。v3の原稿と既刊の本文は変更しない。[最小例](templates/print_v4/demo.json) は挙動の例で、刊行可能な分量の例ではない。

## 原稿を作る人へ

書名、著者、前後書き、章、篇、奥付まで一つのUTF-8 JSONに入れる。文字サイズやページ番号、座標、HTML、空行、編集メモ、審査結果は入れない。本文に「問」「答」「解説」等の役割札を印字しない。語句の自動削除はしない。内容の対比が文だけで伝わるように書く。

必須キーは schema_version（整数4）、id（英小文字と数字で始まる英小文字・数字・ハイフン64字以内、ファイル名は {id}.json）、version（例 1.0.0）、language（ja）、title、author、category、front、chapters、back。subtitle、description、template、cover は任意。cover.palette は ink / paper / red、省略時はIDで安定選択。cover.breaks は書名を何文字目の後で折るかを示す昇順整数配列、最大3個。通常は指定不要。

- front.preface と back.afterword は title と blocks。明示して改頁するときだけ cut を置く。back.colophon は label・text の組の配列。back.blurb は任意の裏表紙文。
- chapters は id、title、items、任意の lead。items は id、title、blocks、任意の template と layout。章と篇のIDは全体で一意。章扉は必要に応じて最初の篇と同居させる。
- blocks の基本は {"type":"p","text":"本文"}。会話は {"type":"speech","speaker":"店主","text":"今日は閉めます。"}。表は type が table、caption、headers（文字列2〜6列）、rows（列数が揃った二次元の文字列配列）。文字列は非空、改行なし。資料参照や外部図版が必須の企画は既存のv3経路を使用し、資料を削ってv4へ変換しない。
- p と speech の role は任意。emphasis は独立して強調する短い一文。punchline はページをめくった直後に見せる段落。篇の先頭は禁止、各篇に一つまで。役割は原稿側で決める。明かす一文を目次・篇題・前段で先に言わない。意味上のネタバレは執筆時にも点検する。

## 篇の選び方

| template | 仕掛け | 指定がない場合 |
|---|---|---|
| qa | 読者に一度考えさせる | めくって結果 |
| reversal | 読者の予測を覆す | めくって別の事実 |
| satire | 建前と現場の落差 | めくって顛末 |
| story | 場面の転換 | めくって次の場面 |
| rank | 台詞三つで差を見せる | speech の speaker は順に三流・二流・一流。役名は表示せず一流の直前で切る |
| compare | 二つの判断を見比べる | layout.part_titles に内容の異なる見出し二本が必須。文字量で左右に分ける |
| visual | 表から気づかせる | 最初の表の直後で切る |
| essay | 随筆 | 自然改頁。必ず一頁に収める場合のみ layout.mode に single |

篇の指定、本の指定、無指定の順に判定。両方省略時は punchline があれば reversal、なければ essay。上の5型は reveal、比較と表は spread、随筆は flow または single。mode は省略可。reveal と spread は最低2ブロック。前後の見出しを付ける場合は layout.part_titles に2文字列を入れる。layout.cut は前半に入れるブロック数。punchline と両方あれば境界が一致すること。通常の reveal は明示境界がなければ最後のブロックを後半にする。前半が長いときは文字量で分ける。読者に見せる順序が重要なら必ず役割か境界を原稿に持たせる。

例として次の篇は、自動で右頁に振り、台詞の続きが同じ見開きに現れないようにする。

```json
{
  "id": "meeting",
  "title": "満場一致",
  "template": "satire",
  "blocks": [
    {"type": "p", "text": "「異議のある方は？」"},
    {"type": "p", "text": "誰も手を挙げなかった。"},
    {"type": "p", "role": "punchline", "text": "エレベーターの中は、反対派でぎっしりだった。"}
  ]
}
```

章の合間も含めて実寸を検査する。見開きと裏面送りを交互に連発すると左右合わせのための区切り頁が増える。同じ章にまとめるか、合間に意味のある短い随筆を置く。ページ数稼ぎのための追加は禁止。[実行と検証](templates/print_v4/README.md)
