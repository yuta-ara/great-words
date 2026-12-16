# 荒木書店 制作システム実装進捗
2026-12-17 JST / 基準 428e29c0873387e7d7e58cd513cbc772a919461d / 着手 main e01dc2f / 専用ブランチ implementation/araki-press-v1

## 実装・検証済み（検証範囲に限定）
- P0: 基準26冊と着手mainの全書籍blob SHA一致。旧31定義と旧棚順、57入力（26冊＋31見本）の生バイトSHA・変換台帳を凍結。旧実効形式の独立比較で5件の救済を確認。設計書13件通読、変更なし。
- P1: schema_version 3（Draft 2020-12）、厳密読取、3基本紙面、旧版互換入口、共通読書順と意味付きXHTML描画、CLIを実装。原本/旧見本を変更せず。
- P2: HTML/EPUB/PDF/電子表紙/縮小表紙生成、入出力SHA・内容比較。既存26冊全件HTML/EPUBの本文値列一致、A5 PDF寸法と全値の抽出存在照合、EPUBCheck（26件、警告・エラー0）。旧31見本とv3基本3見本（計34件）も同様に生成・EPUBCheck成功。混在v3見本（p・speech・quote・list・table・formula・資料）を追加し三媒体比較成功。PDF各冊の代表頁をレンダリングして目視したが全ページ校正ではない。
- P3: 不変オブジェクト鍵、100冊片、256詳細片、1,000件検索片、索引ハッシュ、遅延取得、ローカル検証棚。模擬1,000/10,000書誌の件数、片の大きさ、ID、再生成安定性を試験。Chromiumで320/390/768/1280px（棚、次、目次、連続、戻る、検索）、390pxで既存26冊すべて開いて本文を確認。
- P4: 独立A/Bの署名付き承認照会、自己承認拒否、旧SHA/版/固定題、分量、権利・目視確認、公開許可のゲート、ロック/CAS切替・rollbackの基盤、改稿履歴と重複候補抽出、ベンチマーク計算を実装。公開済みガイド112組を参照データへ索引化。既存30組と合計142組（新規創作112組ではない）。公開アンカー10組は学習用に混在させない。実際の独立審査や非公開評価は未実施。
- P5: 12件の単体試験、旧版比較、媒体、EPUBCheck、ブラウザ試験を実行。GitHub Actions用の検証ワークフローは保存成果物なし・読取権限のみ。既存の公開経路は切替しない。

## 保留・再開事項
- 本番公開・旧経路廃止は未実施。ARAKI_PRIVATE_ROOT、ARAKI_RELEASE_ROOT、ARAKI_APPROVAL_PUBLIC_KEYが供給されていない。既存26冊は旧プレビューのまま。それらを承認済み刊行扱いにしない。設計どおり新刊・未承認原稿を公開しない。
- 非公開の信頼できる署名提供者および配信先設定、試読棚の同一公開範囲の切替検証と復旧試験を先に行う。既存の成果物をGitへ大量追跡・Actions保存成果物として積む方法は採らない。
- 現在の正本は26冊の旧JSON。新刊はv3のみ。旧本文は正式v3へ書き戻さず、互換読取による比較と変換台帳を保持。
- 未完: 1000組までの独自高品質例の追加（残858、未知評価の非公開題材は別途人の承認が必要）、独立した全文レビュー・非公開評価の実測、全PDFの全頁目視、figures/画像権利、厳密な出力逆抽出（PDFの位置順・重複・埋込フォント・実測目次）、compare見開き最適化、端末200%拡大/回転/読書位置の精密復元、差分キャッシュ永続化/100冊バッチ再開/障害注入/公開側検索片完全照合、実行時の原稿確定時刻供給、依存/フォントの全固定、旧試読を維持した本番移行。
- 現行PDFは既存原稿が短いため180頁に達しない。原稿を改変・水増しして合格させない。
- 旧Webはtierのquestionを見出しとして出していたため新互換層は同じ本文を保つ。compareでラベル補足が発生した箇所は変換台帳へ記録。新レイアウトは旧ページ割りの複製ではない。
- 公開前の仕上げ: `python scripts/publish.py validate --all`; `python -m unittest discover -s tests/press -v`; `python tests/press/media_smoke.py`; `python scripts/publish.py build --all --out /tmp/araki-out --epubcheck`; `python scripts/publish.py verify --out /tmp/araki-out`; `python scripts/publish.py preview --out /tmp/araki-out --site /tmp/araki-site`; `python tests/press/browser_smoke.py /tmp/araki-site`。
- GitHub Actionsの実行結果、公開範囲、mainとの非衝突、未完事項を確認後だけ統合。本番currentは承認・全検証・復旧確認まで触らない。
