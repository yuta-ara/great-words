# 荒木書店　JSON入稿と公開

ミューズの納品物は books/{id}.json 一冊一ファイル。既刊を更新するときは同じIDで版番号を上げる。PDF、EPUB、HTML、表紙、サムネイル、棚、current.json は個別にコミットしない。非公開原稿を公開リポジトリに置かない。

## 自動処理

main の書籍JSON変更で Press v3 + v4 validation が起動。検証、組版、EPUBCheck、ブラウザ試験の後、scripts/pages.py が原稿のハッシュと版、棚の全件・詳細へのリンク、各冊の5ファイルの実在とハッシュを検査する。ActionsのSummaryに版とページ数を記録。検証用出力は最後に消去し、公開前の書籍をArtifactsとして配布しない。確認用の棚は手元でも python scripts/watch.py で作れる。公開中の棚の試験は、候補版の確認とは別に実行する。

## 初回の公開設定（管理者）

既定は生成と検査のみ。公開には独立審査A/B、媒体目視、公開許可を含む既存の署名済み承認票が必要。署名鍵はActionsに渡さない。署名の対象は同じ原稿・版・出力ハッシュ。全冊揃わなければ公開しない。従来の本文量と採点条件を維持し、表裏の表紙を含むv4の実測上限は222頁、v3は220頁。

GitHub Pages は main のルートを配信する設定。main への書込権限を信頼する担当だけに限定する。Variables に ARAKI_LEDGER_REPOSITORY（owner/repo 形式の非公開承認台帳）、ARAKI_APPROVAL_PUBLIC_KEY（Ed25519公開鍵の16進表記）を登録。台帳内のパスは approvals/{id}/{原稿のSHA256}.json。Secrets に台帳の内容のみを読む ARAKI_LEDGER_READ_TOKEN と、本リポジトリだけに Contents write を許す ARAKI_PAGES_PUSH_TOKEN を別々に登録。GitHub Pages のビルドを起動できるサービスアカウントを使う。最後に Variables の ARAKI_AUTO_RELEASE を signed にする。

以後は main への書籍追加時、または承認後の手動実行時にだけ公開を試みる。PR・他ブランチからは公開しない。承認漏れ、欠損、同一版の差し替え、無断の取り下げ、main競合で停止。旧棚でファイルが欠けた同一版は署名を照合した上で復旧できる。公開用ファイルと棚を1コミットにまとめ、強制pushしない。公開後はPagesの配備成功と実URLを別に確認する。失敗時は原因を直し最新mainから再実行。承認票や生成物を手作業で偽装しない。
