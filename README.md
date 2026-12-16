# 出版レビュー室

- `books/dx-three-levels.json`: 原稿マスター（100テーマ）
- `epub/`: EPUB 3の本文・目次・スタイル
- `reader.html`: EPUB内部のXHTMLを直接読む校正画面
- `print.html`: A5固定組版の紙書籍プレビュー
- `output/dx-three-levels.epub`: ダウンロード用のリフロー型EPUB（レビュー版）
- `scripts/build.py`: EPUB再パッケージとPDF生成（pip install weasyprint pypdf、Noto CJKフォントが必要）

現版ではJSON変更時にXHTML・print.htmlも更新する必要があります。著者名・出版用表紙・奥付は未確定。Kindle Previewerと実機で要検証。公開原稿はKDP Select登録前に取り下げること。
