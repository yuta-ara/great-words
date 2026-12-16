# 荒木書店

[本棚](https://yuta-ara.github.io/great-words/)

- 新刊の入稿は `books/{id}.json`（schema_version 3）一種類。紙面は flow / compare / turn。
- `scripts/publish.py validate --all` → `build --all --out /tmp/araki-out --epubcheck` → `verify --out /tmp/araki-out`。HTML・EPUB・A5 PDFを共通描画で生成。
- `preview --out /tmp/araki-out --site /tmp/araki-site` は非公開試読専用。公開許可ではない。
- 旧26冊は所有者の明示指示により取り下げ。旧版はGit履歴で復旧可能。旧31見本は互換テストのため保護。
- 公開棚の初期版は空。新刊の公開には署名済みの独立審査・公開許可と承認済みの配信先が必要。 `ARAKI_PRIVATE_ROOT`、`ARAKI_RELEASE_ROOT`、`ARAKI_APPROVAL_PUBLIC_KEY` を実行環境で設定し、`release --out /tmp/araki-out --expected empty`（以後は現行release ID）で切替。未設定時は公開を停止する。
- 設計・制作規則は AGENTS.md、検証と再開手順は IMPLEMENTATION_PROGRESS.md。
