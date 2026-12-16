# 一冊一JSONの入稿仕様

v1.0 ｜ 確定・GPT-6.2 実装着手可 ｜ 2026-12-17 ｜ 荒木書店 制作設計

## 決定

新規の書籍構造は **schema_version 3 の一種類**。本文の基本紙面は **flow、compare、turn の三種類**。共通の順序を決める描画エンジンを一つ置き、出力先の違いは組み方と包装だけに閉じ込める。旧版1・2は読み取り専用の入口。テンプレートを増やす権限を個別の本に持たせない。

基準は main の 428e29c。旧定義31個のうち、paradox、philosophy、psychology の左右と必須欄は同じ。math は式がなくても scene と explanation で成立する。題材名では頁の動きが決まらない。現行の自動探索は残し、書籍別の割当表と、ブラウザ・Pythonそれぞれの型判定を新規入稿から外す。

## 読み取り契約

books/{id}.json の直下だけを対象にする。UTF-8、BOMなし、JSONの重複キー、非有限値、孤立サロゲート、未定義キー、null、空白だけの文字列、空の配列、制御文字を拒否。文字列内の改行は旧版の読取時を除き不可。前後の空白や表記を黙って削らない。任意欄は不要ならキーを省く。配列順が読書順。本文にHTML、Markdown、CSS、スクリプトの解釈を持ち込まない。すべてプレーンテキストとしてエスケープする。

以下の S は空でない文字列、ID は ^[a-z0-9][a-z0-9-]{0,63}$、N は1以上の整数（真偽値不可）、[T] は一件以上の配列。? は省略可。異なる種別の参照は混ぜない。章ID、篇ID、資料IDは各種別内で全巻一意。一度公開したIDを並べ替えで変更しない。

| 階層 | 必須 | 任意・制約 |
|---|---|---|
| Book | schema_version=数値3、id:ID、version:S、title:S、author:S、language="ja"、category:S、template:T、cover:Cover、chapters:[Chapter] | subtitle:S、description:S、sources:[Source]、as_of:S。idとファイル名が一致。version は先頭ゼロなしの非負整数三つをドットで連結。as_of は実在する YYYY-MM-DD |
| Cover | palette:"paper" または "ink" または "red" | breaks:[N]、art:Asset。意味は COVER_GUIDE。文字はBookから一度だけ取得 |
| Chapter | id:ID、title:S、items:[Item] | lead:S。本文の導入として章見出し直後に一度出す |
| Item | id:ID、title:S、blocks:[Block] | template:T（省略時Bookから継承）、split:N、source_ids:[ID]。同じ出典参照を二度書かない |
| Source | id:ID、title:S | url:S、locator:S、date:S。urlかlocatorの一方以上必須。dateは実在する年月日。locatorは版・頁など |
| Asset | sha256:S、alt:S | SHA-256小文字16進64桁。共有の承認済み画像資産だけを指す。任意のパスは受け取らない |

画像は任意。利用する場合は事前登録された assets/{sha256}.jpg が入力。sRGB JPEG、寸法を読み取りハッシュ照合。未登録なら失敗。画像なしの標準表紙と本文ならJSON一個で完結する。URLは https でホスト必須、認証情報なし。外部取得はしない。status、editorial、採点、作業者、公開スイッチ、制作メモを受け付けない。

### Blockの全種類

各種に必須の type を置く。任意の label:S は直前に小さく添え、見出し階層に混ぜない。全種を同じ配列に置ける。入れ子は禁止。

| type | 残りの必須欄 | 任意欄 | 共通の意味 |
|---|---|---|---|
| p | text:S | なし | 一段落 |
| speech | speaker:S、text:S | なし | 話者、台詞の順。かぎ括弧は原文どおり |
| quote | text:S、source_id:ID | なし | 引用と出典参照。書名を勝手に補わない |
| list | ordered:bool、entries:[S] | なし | 順序付き手順か独立した項目。照合上の必要性を審査 |
| table | caption:S、headers:[S]、rows:[[S]] | なし | 2〜6列。見出し一意、全行同じ列数。結合セルなし |
| figure | asset:Asset、caption:S | なし | 図と説明。代替文は内容を説明する |
| formula | text:S、reading:S | なし | 線形の式と日本語での読み。外部計算やTeXの実行なし |

出典IDはすべて sources に解決。巻末は登録順。引用直後と篇末に該当番号へのリンクを置き、資料側から各参照へ戻す。未参照の資料は巻末の参考資料として残す。as_of は該当資料一覧の直前、資料がない場合は巻末に一度。

### T と split の全規則

| T | 使う理由 | 配列をどう読むか |
|---|---|---|
| flow | 論考、辞典、物語。連続して読む | split禁止。全要素を順番に流す |
| compare | 同じ条件の複数の判断を見比べる | split必須。前半、後半の先頭に異なるlabelが必須。左右とも本文を含む |
| turn | 先に自分で考える余地がある | split必須。前半を読んでから後半に移る。解答を画像や操作の内側に隠さない |

split は先行させるブロック数。1以上、blocks.length 未満。左右や前後は blocks[0:split] と blocks[split:]。空側は禁止。混在する本は篇単位で上書きし、章単位の例外を作らない。

## 描画と改頁

順序は表紙、目次、章題、導入、篇題、各ブロック、篇末参照、次の篇、次章、巻末資料。目次は章と篇の二階層。安定したアンカーを ch-{chapter.id}、it-{item.id}、src-{source.id} とする。本文照合用の位置は篇IDと0始まりブロック番号。表は表題、列名、行順。画像はハッシュ、代替文、説明を照合する。

- HTML は見出しと本文を意味順に出す。compare は広い見開きで二面、狭幅は縦。turn の後半は頁送りの最初の行へ。連続表示では間を空けて続ける。JavaScriptなしでも全内容を読める。
- EPUB 3.3 はリフロー。章ごとにXHTML、目次、manifest、spine、表紙、資料を組む。比較も一列のまま順に読む。turn は後半の前で改頁を希望するだけで、端末の分割を優先する。固定高、答えの非表示、見開き強制をしない。
- PDF は横書き左綴じA5。本文の奇数頁は右。flow は自然に流し、compare は両側がそれぞれ一頁に収まり次の開始頁が左のときだけ見開きに置く。他はラベルを保って順に流す。turn は分割点で次頁へ、既に頁頭なら何もしない。白紙の挿入、文字縮小、末尾切り捨て禁止。詳細は DESIGN_GUIDE.md。

## 最小の構造見本

各見本は一冊として解析できる短い入力。分量や刊行審査の見本には使わない。

### flow

```json
{
  "schema_version": 3,
  "id": "sample-flow",
  "version": "1.0.0",
  "title": "棚の左端",
  "author": "荒木書店",
  "category": "随筆",
  "language": "ja",
  "template": "flow",
  "cover": {
    "palette": "paper"
  },
  "chapters": [
    {
      "id": "c1",
      "title": "昼の風景",
      "items": [
        {
          "id": "u1",
          "title": "在庫の確認",
          "blocks": [
            {
              "type": "p",
              "text": "棚卸しの途中で「今いくつ？」と聞く。"
            },
            {
              "type": "p",
              "text": "新人は棚の左端へ戻った。「ひとつ」"
            }
          ]
        }
      ]
    }
  ]
}
```

### compare

```json
{
  "schema_version": 3,
  "id": "sample-compare",
  "version": "1.0.0",
  "title": "駅までの五分",
  "author": "荒木書店",
  "category": "随筆",
  "language": "ja",
  "template": "compare",
  "cover": {
    "palette": "ink"
  },
  "chapters": [
    {
      "id": "c1",
      "title": "昼の風景",
      "items": [
        {
          "id": "u1",
          "title": "同じ時計",
          "blocks": [
            {
              "type": "p",
              "text": "乗る人は、発車まで五分もあると言う。",
              "label": "乗客"
            },
            {
              "type": "p",
              "text": "送る人は、別れまで五分しかないと言う。",
              "label": "見送り"
            }
          ],
          "split": 1
        }
      ]
    }
  ]
}
```

### turn

```json
{
  "schema_version": 3,
  "id": "sample-turn",
  "version": "1.0.0",
  "title": "余った一席",
  "author": "荒木書店",
  "category": "随筆",
  "language": "ja",
  "template": "turn",
  "cover": {
    "palette": "red"
  },
  "chapters": [
    {
      "id": "c1",
      "title": "昼の風景",
      "items": [
        {
          "id": "u1",
          "title": "予約席",
          "blocks": [
            {
              "type": "p",
              "text": "開店前に満席の食堂で、店主が椅子を一つ空けておいた。"
            },
            {
              "type": "p",
              "text": "昼休みの終わりに、ようやく店主が座った。"
            }
          ],
          "split": 1
        }
      ]
    }
  ]
}
```

## 旧31種の移行対応表

表は 428e29c の templates/web-preview.json に対応。括弧内は旧ラベル。旧版で指定された空でない template_labels[key] が優先。左右を左から連結する。旧必須に加え両側に一つ以上の非空値が必要。表のIDは読取変換専用で、新Tとして登録しない。

| 旧ID | 新T | 前半の順 | 後半の順 | 旧必須 |
|---|---|---|---|---|
| tier | compare | question（問い） → third（三流） → second（二流） | first（一流） → explanation | question, third, second, first, explanation |
| qa | turn | question（問い・事例） | answer（答え） → explanation → conclusion | question, answer, explanation |
| contrast | compare | bad（陥りやすい行動） → good（見直した行動） | explanation → conclusion | bad, good, explanation |
| practical | flow | scene | explanation → conclusion | scene, explanation |
| satire | compare | spoken（表の発言） → inner_voice（心の字幕） | explanation | spoken, inner_voice, explanation |
| speech | compare | risky_statement（注意が必要な発言） → alternative（言い換え例） | explanation | risky_statement, alternative, explanation |
| dictionary | flow | definition | explanation → conclusion | definition, explanation |
| paradox | flow | summary | explanation → conclusion | explanation |
| philosophy | flow | summary | explanation → conclusion | explanation |
| psychology | flow | summary | explanation → conclusion | explanation |
| stop | flow | habit（やめること） → scene | explanation → alternative（代わりに） → conclusion | explanation |
| habit | flow | habit（習慣） → scene | explanation → practice（試し方） → conclusion | explanation |
| reality | compare | belief（世間の常識） → reality（実際） | explanation → conclusion | explanation |
| age | flow | age_range（時期） → scene | explanation → conclusion | explanation |
| regret | flow | regret（後悔） → scene | explanation → alternative（別の選択） → conclusion | explanation |
| hidden | compare | spoken（建前） → inner_voice（本音） | explanation → conclusion | explanation |
| signal | flow | signal（兆候） → scene | explanation → conclusion | explanation |
| priority | compare | keep（残すもの） → discard（捨てるもの） | explanation → conclusion | explanation |
| divergence | compare | path_a（選択A） → path_b（選択B） | explanation → conclusion | explanation |
| myth | compare | myth（思い込み） → reality（実際） | explanation → conclusion | explanation |
| roi | compare | investment（かけるもの） → return（得るもの） → scene | explanation → conclusion | explanation |
| observation | flow | scene → observation（気づいたこと） | explanation → conclusion | explanation |
| counterfactual | turn | premise（もしも） → scene | explanation → conclusion | explanation |
| negative_example | flow | bad（失敗する行動） → scene | explanation → alternative（別のやり方） → conclusion | explanation |
| survival | flow | scene → problem（困りごと） | explanation → practice（切り抜け方） → conclusion | explanation |
| time_horizon | compare | now（今） → later（その先） | explanation → conclusion | explanation |
| failure | flow | scene → failure（失敗） | explanation → alternative（次の手） → conclusion | explanation |
| aphorism | turn | quote | explanation → conclusion | explanation |
| math | turn | scene → formula（式・モデル） | explanation → conclusion | explanation |
| future | compare | present（現在） → prediction（予測） | explanation → conclusion | explanation |
| letter | flow | recipient（宛先） → letter_opening | explanation → conclusion | explanation |

### 無損失で読む順序

1. v1で欠けた書籍IDだけファイル名を補う。v1/v2は book.template、凍結した旧books割当、editorial.suggested_format、最後にv1はtier・v2はpracticalの順。未知IDはエラー。全篇が表を満たさず、かつ全篇にsceneとexplanationがあれば、現行互換で全巻practicalを選ぶ。それ以外の不備は停止。新規v3にこの救済を使わない。
2. 基準時の26冊中、corporate-rpg-wiki、human-bugs、professional-combat-power、study-after-ai、why-useless-work の5冊はこの救済に該当する。指定IDと実際の表示IDを両方記録する。math も scene だけが左欄なら式を創作しない。
3. chapters 配列順、同一章の items 元順。旧正整数IDは章に c、篇に u を付けて文字列化。英数字の旧IDは同じ接頭辞を付ける。衝突・不正・孤立は停止。theme を篇題、各非空フィールドは元の文字列を保つ p にする。旧quoteやformulaにも架空の出典や読みを足さない。元の改行は互換層のテキスト内で保持し、正式変換は段落の対応を承認後に行う。
4. flow はsplitなし。他は旧左の出力個数をsplitとする。compare の最初のラベルがなければ前半「比較」、後半「読み解き」を互換表示上だけで補う。既存ラベルと同じなら「前半」「後半」の組を使い、補完は対応台帳に残す。元のラベルを消す必要が出たら停止する。書籍既定は表のT。
5. author欠落は互換表示で著者を省く。category欠落は既存の「仕事・ビジネス」、languageはja、表紙は元色を互換表示に限り維持。元の sources は登録順とURLを保持し、ID欠落は legacy-連番、旧文字列IDは出現順で s1 等へ対応付け、source_ids も引き直す。law_as_of は確認後にas_ofへ。日付を推測しない。
6. 旧JSONを一切書き戻さない。表示外のsummary、独自欄、欠落書誌、未解決参照、旧管理欄は元パスと値のハッシュ、表示・非表示、理由を非公開の変換台帳に残す。旧原本を保存する。新規則を満たさない互換表示はv3として出荷できない。正式変換の前に旧表示全文、欄順、ラベル、出典、件数を照合し、差分は人が判断する。

旧定義を凍結するのは過去の意味の保存に限る。新刊では表への行追加も個別HTMLも不要。
