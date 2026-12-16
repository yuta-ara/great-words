# 原稿JSONサンプル（全31形式）

各ファイルは schema_version: 2 の書籍原稿を丸ごと示す見本。2章・2項目を収録し、当該形式の必須・任意の表示キーをすべて含む。

新しい本を書く場合は選んだ形式のファイルを複製し、id（ファイル名と同じ）、title、subtitle、category、章・項目の本文を変更して books/ に保存する。status は実際の編集状態に合わせる。文体と分量は EDITORIAL_GUIDE.md に従う。サンプルは書棚に登録されず、出版用の完成原稿ではない。

- id と chapter は項目を章に結び付ける。chapter には chapters 内の id を指定する。
- template は下表の ID をそのまま使用する。
- 本文内の段落は JSON 文字列中の \n で表す。
- 任意項目は必要に応じて省略できる。左右両側に表示する本文が必要。
- 必須項目と左右の配置は [レジストリ](../web-preview.json) を参照。
- [テンプレート仕様書](../../TEMPLATE_USAGE.md)／[執筆ガイド](../../EDITORIAL_GUIDE.md)

| ID | 形式 | サンプル |
|---|---|---|
| tier | 三段階比較 | [tier.json](tier.json) |
| qa | 問答・事例解説 | [qa.json](qa.json) |
| contrast | 二者比較 | [contrast.json](contrast.json) |
| practical | 実践コラム | [practical.json](practical.json) |
| satire | 本音と建前・風刺 | [satire.json](satire.json) |
| speech | 発言の見直し | [speech.json](speech.json) |
| dictionary | 職場図鑑 | [dictionary.json](dictionary.json) |
| paradox | 逆説コラム | [paradox.json](paradox.json) |
| philosophy | 人生論 | [philosophy.json](philosophy.json) |
| psychology | 心理・行動分析 | [psychology.json](psychology.json) |
| stop | やめること | [stop.json](stop.json) |
| habit | 習慣 | [habit.json](habit.json) |
| reality | 現実 | [reality.json](reality.json) |
| age | 年齢別 | [age.json](age.json) |
| regret | 後悔 | [regret.json](regret.json) |
| hidden | 本音と建前 | [hidden.json](hidden.json) |
| signal | 兆候 | [signal.json](signal.json) |
| priority | 優先順位 | [priority.json](priority.json) |
| divergence | 格差の要因 | [divergence.json](divergence.json) |
| myth | 誤解 | [myth.json](myth.json) |
| roi | 費用対効果 | [roi.json](roi.json) |
| observation | 人間観察 | [observation.json](observation.json) |
| counterfactual | 思考実験 | [counterfactual.json](counterfactual.json) |
| negative_example | 反面教師 | [negative_example.json](negative_example.json) |
| survival | 処世術 | [survival.json](survival.json) |
| time_horizon | 時間軸 | [time_horizon.json](time_horizon.json) |
| failure | 失敗学 | [failure.json](failure.json) |
| aphorism | 短文・格言 | [aphorism.json](aphorism.json) |
| math | 数学的思考 | [math.json](math.json) |
| future | 未来予測 | [future.json](future.json) |
| letter | 手紙 | [letter.json](letter.json) |
