# 荒木書店

[本棚を開く](https://yuta-ara.github.io/great-words/)　｜　[AI用の制作プロンプト](BOOK_PRODUCTION_PROMPT.md)　｜　[入稿と公開](JSON_DELIVERY.md)

## 他の生成AIに一冊頼む

[制作プロンプト](BOOK_PRODUCTION_PROMPT.md)の依頼文を企画を練った会話の続きに貼る。Museなどの執筆担当が、指定、着眼点、除外した案、確かめたい仮説を引き継ぐ。テーマだけでも開始できる。指定書名があればそのまま追記する。公開も任せる場合だけ、入稿・公開・本文確認までと明記する。執筆のみの依頼や書き込み権限がない場合は非公開の完成JSONを受け取る。

## 本を作る

1. [共通指示](AGENTS.md)から始める。[十二の構成例](BOOK_FORMS.md)と[十の声と語りの設計](BOOK_PRODUCTION_GUIDE.md)で、読者がなぜ先を読みたいか決める。独自形式も可。章節数・文の長さは内容に合わせる。[新刊の執筆ガイド](WRITING_GUIDE.md)を使い、執筆前に既刊本文や例文集を読ませない。全編を書いてから[自己点検](QUALITY_GUIDE.md)と[改稿](REVISION_GUIDE.md)を行う。
2. [v4入稿規則](BOOK_JSON_V4.md)に従い一冊一JSONを作る。新刊は公開用の完成原稿だけを `books/{id}.json` に入れる。事前の確認は `python3 scripts/check_manuscript.py /private/path/{id}.json`。[環境と確認方法](JSON_DELIVERY.md)
3. main に入った書籍JSONを [所有者許可の自動刊行](.github/workflows/owner-auto-release.yml) が検査する。対象版の棚への反映と公開URLの本文まで確かめる。署名経路の条件と改版手順は[入稿と公開](JSON_DELIVERY.md)参照。

検証環境の全件確認には `python3 scripts/publish.py validate --all` を使う。組版と媒体照合は[組版ガイド](templates/print_v4/README.md)、実装経緯は[実装記録](IMPLEMENTATION_PROGRESS.md)にある。旧26冊は所有者の指示で取り下げ済み。旧31見本は互換試験用。
