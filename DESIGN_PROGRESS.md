# 荒木書店 制作設計 共有進捗

v1.0 ｜ 全設計確定 ｜ 2026-12-17 ｜ design/araki-production-v1 → main

設計担当は共通仕様、編集ガイド、審査、代表例と移行計画を担当。GPT-6.2 は確定済みの設計単位から別ブランチで実装、試験、移行、公開作業を担当。人間がテーマとネタを決める。既存書籍本文、EDITORIAL_GUIDE.md v3.0（428e29c）、他スレッドの成果物は保護する。設計担当は実装・本番に触れない。

| 区分 | ファイル | 状態 |
|---|---|---|
| A 編集 | QUALITY_GUIDE / REVISION_GUIDE / STRUCTURE_GUIDE / BRAND_GUIDE / TITLE_GUIDE | v1.0 確定・実装着手可 |
| B 入稿・組版 | JSON_ARCHITECTURE / DESIGN_GUIDE / COVER_GUIDE | v1.0 確定・実装着手可 |
| C 基準例 | BENCHMARK_GUIDE / editorial/examples / editorial/benchmark | v1.0 確定・実装着手可 |
| D 引継ぎ | IMPLEMENTATION_SPEC / AGENTS | v1.0 確定・実装着手可 |

確定版はリポジトリ直下の各文書と指定のデータに保存する。再開時はこの表、設計ブランチ先頭、mainとの差分を照合し、未完がなければ IMPLEMENTATION_SPEC.md の P0 から実装する。実装着手後の変更は版、理由、影響先、旧版の扱い、再試験をここに追記する。

変更履歴　v1.0 初版。実装済み仕様の変更なし。

## 実装担当の入口

[AGENTS.md](AGENTS.md) → [IMPLEMENTATION_SPEC.md](IMPLEMENTATION_SPEC.md) のP0から開始。仕様の確定と動作の検証は区別する。セクション別に以下を参照。

- 編集は [BRAND_GUIDE.md](BRAND_GUIDE.md)、[EDITORIAL_GUIDE.md](EDITORIAL_GUIDE.md)（参照専用）、[TITLE_GUIDE.md](TITLE_GUIDE.md)、[STRUCTURE_GUIDE.md](STRUCTURE_GUIDE.md)
- 審査と改稿は [QUALITY_GUIDE.md](QUALITY_GUIDE.md)、[REVISION_GUIDE.md](REVISION_GUIDE.md)、[BENCHMARK_GUIDE.md](BENCHMARK_GUIDE.md)
- 入稿と媒体は [JSON_ARCHITECTURE.md](JSON_ARCHITECTURE.md)、[DESIGN_GUIDE.md](DESIGN_GUIDE.md)、[COVER_GUIDE.md](COVER_GUIDE.md)
- 練習と評価は [reference-v1.json](editorial/examples/reference-v1.json) 20組と [anchors-v1.json](editorial/benchmark/anchors-v1.json) 10組。後者も公開資料のため、未知問題は別途非公開で用意する。

設計時の確認範囲は旧定義31種、基準26冊の実効形式、v3見本3件の構造、代表例30組の形式と重複。実装、実機組版、独立評価の実測、移行、本番公開は未実施。着手後は実装側のブランチと対象版を照合する。

## 2026-12-17 人の承認による変更（v1.1）

- 公開参考・校正データは1000組から厳選150組へ。既存20＋ガイド再索引112＋新規8（執筆用140）、校正10。非公開評価は別扱い。変更先 BENCHMARK_GUIDE.md、AGENTS.md、IMPLEMENTATION_PROGRESS.md、データ、試験。
- 人の明示指示により以前制作した26冊を全件取り下げ、本文・旧出力・専用読書画面をmainから削除。旧31見本、設計、評価履歴、本文の凍結ハッシュ、旧コミットは保持し、履歴から照合・復旧可能。新棚は承認済み新刊のみ対象。

## 2026-12-17 人の承認による変更（v1.2）

- AGENTS.mdに執筆完遂義務を追加し、BOOK_PRODUCTION_PROMPT.mdを全AI共通の配布用プロンプトとして新設する。途中終了・計画だけの完了・未完の水増しを防ぎ、5〜10篇単位の実本文保存→直ちに次篇、強制停止時の具体的な再開記録を義務化。本文4万〜7万字・組版180〜220頁、独立審査・公開許可、参照専用ガイドは変更しない。ドキュメントのみの変更。公開棚の動作や原稿には影響しない。

## 2026-12-17 v1.3　自動組版

見せ場をめくる前に読ませないため、共通構造v4に役割指定、前後書き、8種類の紙面を導入。旧版は変換せず維持。BOOK_JSON_V4.md と templates/print_v4/README.md が新刊の実装仕様。共通の検証・生成、非公開の差分更新、ブラウザ試験、執筆担当向け指示に反映。公式棚の許諾・審査条件は維持。既刊の原本・出力、参照専用の執筆ガイド、公開中の目録は書き換えない。

変更時は tests/press/test_fixed.py、既存の回帰試験、EPUBCheck、tests/press/fixed_browser.py を再実行する。ページ数は改版ごとに実測し、紙面の自動比較点は出版審査に流用しない。

## 2026-12-17 v1.4　オーナー承認による限定復旧・公開

- 所有者の明示承認「はい、14冊全てをオーナー承認で公開」により、main `5b56f7c06c1bdaabe3f515561839fd1e0dfc82c0` の books ツリー `e730da079a16aeceaa05a11f0c25252fd401cb20` の14冊に限って、既存の `scripts/pages.py --owner` を使用する。
- 既存6冊の棚に表紙しか存在せず本文・EPUB・PDFが欠落していたため、全14冊の原稿を変更せず再組版・検証後に媒体と棚を一つのコミットで切り替える。
- 新しい限定ワークフローは対象ツリーと冊数の厳密照合、全件のスキーマ・媒体検査、EPUBCheck、ブラウザー試験、mainの競合検査を要求する。署名付き通常公開経路は変更しない。対象外の原稿や改稿版にはこの承認を適用しない。独立審査は未実施のまま記録し、合格票を作らない。
- GitHub Pages の実配信はコミット後に別途確認する。結果は IMPLEMENTATION_PROGRESS.md に記録する。

## 2026-12-17 v1.5　追加11冊のオーナー承認・限定配信

- 所有者の「審査はokです」「公開して」により、main `270c4e195e3aecf5c6c14c8050fcd26c0edfeb7e` の books ツリー `e1495ec4e72e54e182f8edb79b9caec881b8b4ab` の現行25冊（既刊14冊＋新刊11冊）に限ってオーナー承認で公開する。今後の原稿変更や追加に承認を流用しない。
- 既刊14冊の原稿blob SHAは前回承認時と全件一致。既刊の不変媒体は原稿・組版鍵・版・書名の一致と全面媒体照合を再確認して再利用し、新刊11冊を生成する。全25冊の検証・実配布棚のブラウザー試験を成功させてから一括fast-forwardする。既刊媒体を上書きしない。
- 独立署名の通常公開経路は変更せず、独立審査を実施したとは記録しない。

## 2026-12-17 v1.6　新刊自動公開の恒常オーナー承認

- 所有者の明示回答「はい、今後も合格した新刊を自動公開」に基づき、mainへ追加された完成原稿の新規書誌IDのみ、機械検証成功後にオーナー承認ルートで公開する。独立審査の実施・合格を偽らない。既刊の改版・削除・差し替えを自動化しない。
- 自動公開の新しい入口は `scripts/owner_auto_release.py` と `.github/workflows/owner-auto-release.yml`。既刊媒体を照合再利用、不合格新刊を個別保留、適格新刊を結合し、全選択棚を検査して一括更新する。通常の署名付き経路は維持し、設定がsignedならそちらを優先する。保存成果物なし。
- `scripts/pages.py` の照合対象指定は自動公開の選択済み棚に限定。引数を省略する通常経路の全冊必須条件はそのまま。回帰試験を追加。900MiB/100MiB容量ガード、mainの競合チェック、公開後のPages配信確認を行う。
