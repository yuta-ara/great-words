# 荒木書店

[本棚を開く](https://yuta-ara.github.io/great-words/)　｜　[AI用の制作プロンプト](BOOK_PRODUCTION_PROMPT.md)　｜　[入稿と公開](JSON_DELIVERY.md)

## 他の生成AIに一冊頼む

下の書名と内容を差し替えて渡す。形式の指定は任意。

```text
https://github.com/yuta-ara/great-words の最新mainで AGENTS.md と
BOOK_PRODUCTION_PROMPT.md を順に読み、荒木書店の一冊を執筆・公開まで進めてください。
書名「ここに指定書名」
内容「誰の、どんな問題を、どの場面まで掘り下げてほしいか」
構成と語り口は読者にとって一番面白いものを選んでください。
GitHubに書き込めない場合は、検証済み範囲を添えて完成原稿のJSONを納品してください。
```

原稿だけ欲しいときは「執筆・公開まで」を「執筆・JSON納品まで」に替える。執筆だけを頼んだ場合も原稿納品まで。入稿は公開を依頼され、対象のリポジトリへ書き込める担当が行う。

## 本を作る

1. [共通指示](AGENTS.md)から始める。[十二の構成例](BOOK_FORMS.md)と[十の声・形式別の改稿](BOOK_PRODUCTION_GUIDE.md)で、読者がなぜ先を読みたいか決める。長編の章数や一節の長さはその本に合わせる。
2. [v4入稿規則](BOOK_JSON_V4.md)に従い一冊一JSONを作る。新刊は公開用の完成原稿だけを `books/{id}.json` に入れる。事前の確認は `python3 scripts/check_manuscript.py /private/path/{id}.json`。[環境と確認方法](JSON_DELIVERY.md)
3. main に入った書籍JSONを [所有者許可の自動刊行](.github/workflows/owner-auto-release.yml) が検査する。対象版の棚への反映と公開URLの本文まで確かめる。署名経路の条件と改版手順は[入稿と公開](JSON_DELIVERY.md)参照。

検証環境の全件確認には `python3 scripts/publish.py validate --all` を使う。組版と媒体照合は[組版ガイド](templates/print_v4/README.md)、実装経緯は[実装記録](IMPLEMENTATION_PROGRESS.md)にある。旧26冊は所有者の指示で取り下げ済み。旧31見本は互換試験用。
