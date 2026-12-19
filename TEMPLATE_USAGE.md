# 荒木書店 共通テンプレート仕様

> 旧形式の互換確認用。通常の新刊は [制作プロンプト](BOOK_PRODUCTION_PROMPT.md) と [v4入稿規則](BOOK_JSON_V4.md) に従う。

## 担当範囲

- `EDITORIAL_GUIDE.md` は文章の内容・文体・品質。テンプレート担当は変更しない。
- `books/*.json` は書籍の原稿。表示・出力の都合で本文を書き換えない。
- `templates/web-preview.json` は構造・表示項目・左右ページの順番を管理する唯一の定義元。
- `preview-templates.js` は生成物。手動編集せず、`python scripts/template_catalog.py` で再生成する。
- Web閲覧・HTML・EPUB・PDFは同じテンプレート定義を読む。内部の審査状態は本文に表示しない。必要な出典は巻末に表示する。

## 対応する形式（執筆ガイド30種類＋互換用1種類）

| ID | 形式 | 左ページの項目キー | 右ページの項目キー |
|---|---|---|---|
| `tier` | 三段階比較 | `question`、`third`、`second` | `first`、`explanation` |
| `qa` | 問答・事例解説 | `question` | `answer`、`explanation`、`conclusion` |
| `contrast` | 二者比較 | `bad`、`good` | `explanation`、`conclusion` |
| `practical` | 実践コラム | `scene` | `explanation`、`conclusion` |
| `satire` | 本音と建前・風刺 | `spoken`、`inner_voice` | `explanation` |
| `speech` | 発言の見直し | `risky_statement`、`alternative` | `explanation` |
| `dictionary` | 職場図鑑 | `definition` | `explanation`、`conclusion` |
| `paradox` | 逆説コラム | `summary` | `explanation`、`conclusion` |
| `philosophy` | 人生論 | `summary` | `explanation`、`conclusion` |
| `psychology` | 心理・行動分析 | `summary` | `explanation`、`conclusion` |
| `stop` | やめること | `habit`、`scene` | `explanation`、`alternative`、`conclusion` |
| `habit` | 習慣 | `habit`、`scene` | `explanation`、`practice`、`conclusion` |
| `reality` | 現実 | `belief`、`reality` | `explanation`、`conclusion` |
| `age` | 年齢別 | `age_range`、`scene` | `explanation`、`conclusion` |
| `regret` | 後悔 | `regret`、`scene` | `explanation`、`alternative`、`conclusion` |
| `hidden` | 本音と建前 | `spoken`、`inner_voice` | `explanation`、`conclusion` |
| `signal` | 兆候 | `signal`、`scene` | `explanation`、`conclusion` |
| `priority` | 優先順位 | `keep`、`discard` | `explanation`、`conclusion` |
| `divergence` | 格差の要因 | `path_a`、`path_b` | `explanation`、`conclusion` |
| `myth` | 誤解 | `myth`、`reality` | `explanation`、`conclusion` |
| `roi` | 費用対効果 | `investment`、`return`、`scene` | `explanation`、`conclusion` |
| `observation` | 人間観察 | `scene`、`observation` | `explanation`、`conclusion` |
| `counterfactual` | 思考実験 | `premise`、`scene` | `explanation`、`conclusion` |
| `negative_example` | 反面教師 | `bad`、`scene` | `explanation`、`alternative`、`conclusion` |
| `survival` | 処世術 | `scene`、`problem` | `explanation`、`practice`、`conclusion` |
| `time_horizon` | 時間軸 | `now`、`later` | `explanation`、`conclusion` |
| `failure` | 失敗学 | `scene`、`failure` | `explanation`、`alternative`、`conclusion` |
| `aphorism` | 短文・格言 | `quote` | `explanation`、`conclusion` |
| `math` | 数学的思考 | `scene`、`formula` | `explanation`、`conclusion` |
| `future` | 未来予測 | `present`、`prediction` | `explanation`、`conclusion` |
| `letter` | 手紙 | `recipient`、`letter_opening` | `explanation`、`conclusion` |

## 原稿JSONサンプル（全31形式）

[サンプル一覧](templates/samples/README.md) から形式ごとの完全なJSON見本を選ぶ。全31種類に2章・2項目を用意し、表示可能な全キーを収録した。執筆時には該当ファイルを複製して原稿の内容・ID・章・項目を差し替える。サンプルは books/ ではなく templates/samples/ に置き、書棚の対象にしない。

## 原稿の契約

通常は schema_version: 2、id、title、chapters、items、template を指定する。各章に id と title、各項目に id、chapter、theme、テンプレートに応じた文字列を指定する。必須項目はレジストリの required を参照。章IDと項目IDは重複不可。左右とも表示できる本文が必要。空欄の任意項目とラベルは表示しない。template_labels で必要な表示名を変更できる。

形式を明示していない既存原稿はレジストリの書籍別対応、editorial.suggested_format、schema_version の順で選ぶ。固有の構造がまだない scene/explanation 型の既存原稿は practical を互換表示する。原稿から情報を作り足さない。旧DX本（schema_version: 1）のIDはファイル名から補う。

## 書籍の追加と生成

```sh
python scripts/template_catalog.py --check
python scripts/template_catalog.py
python scripts/test_templates.py
python scripts/test_templates.py --pdf
python scripts/export_books.py negotiation-business --formats html,epub,pdf
python scripts/export_books.py --all --formats epub
```

PDFには WeasyPrint、pypdf、日本語フォントが必要。EPUBは epubcheck で検証する。汎用出力先は output/generic/（--destination で変更可能）。旧DX専用出力はそのまま維持する。生成コマンドは原稿や既存出力を変更せず、正式刊行の承認も行わない。

PDFはA5、長文は次ページに流す。ページ数を固定値で合格させず、実測ページ数を出力する。EPUBはリフロー型。Webの左右見開きと紙面の実ページ数は別物。

GitHub Actions の Check all book templates が、全形式の見本、既存原稿のHTML・EPUB出力、見本PDF、既存EPUBのepubcheckを検証する。成功後、最新mainから書棚データを再生成する。検証成果物は保存しない。実機の読書操作、Kindle端末での表示、実際の本の組版品質は別途確認する。

## 登録中の書籍と指定形式

| 原稿ID | 指定形式 |
|---|---|
| dx-three-levels | tier |
| political-answers | qa |
| deception | contrast |
| ai-users | contrast |
| fast-work | practical |
| office-inner-voices | satire |
| power-harassment | qa |
| out-of-line | speech |
| bad-at-work | contrast |
| negotiation-business | qa |
| negotiation-daily | qa |
| office-craftsmen | dictionary |
| play-at-work | paradox |
| psychology-of-slacking | psychology |
| sophistry | qa |
| work-life-integrated | philosophy |
| corporate-rpg-wiki | satire |
| effort-roi | roi |
| god-human-design | counterfactual |
| human-bugs | dictionary |
| life-expected-value | math |
| office-mathematics | math |
| professional-combat-power | contrast |
| statistics-and-lies | math |
| study-after-ai | philosophy |
| why-useless-work | paradox |

指定形式と実際の互換表示は異なることがある。正式原稿で各形式の必須項目を満たせば、原稿JSONを追加・更新するだけで切り替わる。
