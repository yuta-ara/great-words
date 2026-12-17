# 荒木書店　A5固定組版 1.0

状態　校正用8型を実装済み。既存の本棚からは独立。既刊データを上書きしない。入稿データ生成とEPUBは対象外。

## 動かす

Python 3.12、Linux、fonts-noto-cjk を使用。別の場所にある場合は NOTO_DIR に NotoSerifCJK と NotoSansCJK の Regular・Bold の TTC があるディレクトリを指定する。先頭の書体は日本語。フォント本体は同梱しない。

```sh
cd templates/print_v4
python -m pip install -r requirements.txt
python layout.py demo.json out
python verify.py demo.json out/selection.pdf
```

一冊ごとに別プロセスと空の出力先を使う。終了コードが0で検証も通った版だけを採用する。selection.pdf は文字を保持し、目次リンクとしおりを持つ。selection.html はPDF紙面の画像と代替テキストを内蔵する。ネット接続不要。左右タップ、横スワイプ、矢印キー、目次で移動。横縦比6対5以上で自動見開き。単頁に切り替え可能。拡大しても改行は固定。

## 紙面を決める

横書き左綴じ。表紙を1として偶数頁が左、奇数頁が右。本文は明朝10pt、行送り16〜18pt。内側54pt、外側43pt。表紙、見返し、扉、前書き、目次、各章扉と各篇、後書き、奥付、裏表紙の順。表紙の palette は ink / paper / red、breaks は書名の何文字目の後で折るかを昇順で指定。目次は前後書き、章、篇の合計13件ごとに一頁。

demo.json を最小例とする。各章の items で template を省略すると本の指定を継承する。layout.cut は前半に置く blocks の数。前後書きでは節直下の cut が任意の改頁位置。part_titles は前後で異なる見出し二本。省略時は前半に篇名を置き、後半は本文から始める。

|template|layout.mode|紙面と使い分け|
|---|---|---|
|qa|reveal|問いを明朝で低めに置く。めくった先の最初の行で事情がわかるようにする|
|reversal|reveal|最初の断言はゴシック。明朝で別の事実を見せ、読み手の判断を覆す|
|rank|reveal|最初に二つの台詞を並べ、残る一つを次頁の頭へ。順位の札は印字しない|
|satire|reveal|発言と現場の落差を見せる。見出しの下に細い罫を引く|
|story|reveal|場面が変わるところで切る。広めの行間と字下げで間を取る|
|compare|spread|左右の見出しと罫の位置を揃える。part_titles 必須。左右の見出しは同じ行数を推奨|
|visual|spread|左に表を含め、右で数字の意味を読ませる|
|essay|single / flow|一頁で閉じるか、長い文章を自動で送る。cut と part_titles は使わない|

reveal は奇数頁から始め、裏に続きを置く。spread は偶数頁開始。左右が合わない場合は SIDE_CONFLICT で停止する。前書きの自然な切れ目、篇の並び、章の境目を再検討する。自動の白紙挿入、縮小、文の切り捨てで帳尻を合わせない。固定頁で収まらない場合は OVERFLOW。表は途中分割しない。

## 原稿の境界

- p は text。speech は speaker と text。rank の前半には順に三流・二流の speech を置き、後半先頭に一流の speech を指定する。これらは内部の識別にのみ使う。通常の人名は表示する。
- 旧見本の「問」「答」「解説」等の役割札は廃止。句読点や余白、文章の中身で転換を伝える。本文に含まれる語句は一括置換しない。独立した札を検出した場合は原稿を確認する。
- table は caption、headers（2〜6列の文字列配列）、rows（同じ列数の文字列配列の配列）。図版・出典・制作管理データには未対応。外部原稿の完全なスキーマ検証は行わない。
- 実装確認用の demo.json は短い架空例。既刊を使った校正用選集は同梱しない。校正ではPDFの寸法、本文の所在、見出し札、リンク先を verify.py で照合し、最後に実寸で改行や余白を目視確認する。
