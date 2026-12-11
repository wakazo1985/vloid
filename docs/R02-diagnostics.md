# R02 — ログ基盤・ジョブ永続化

対象: R01 の L01/L02/L10/L13。

## 実装
- job_diagnostics.py: Python標準ライブラリで UTC ISO 8601 時刻、ジョブイベントJSONL、例外スタック、flush/fsync、同一ディレクトリ一時ファイル＋os.replaceによるJSON保存を実装。Windows msvcrt / POSIX flock でアプリと総合試験の同一作業フォルダ排他。プロセス終了でOSがロックを解放。
- ui_jobs.py: 受付時から job-state.json, job-events.jsonl, generation.log を保存。入力のハッシュ・バイト数、Python版、VRM形式、処理段階、日時、終了コード、例外型/全文を記録。セットアップ不足・画像解析例外も永続化。生成出力ログは追記。ジョブ状態の書込失敗を成功扱いしない。状態を再起動時に復元、未終了は中断、破損/旧版の状態なしは失敗扱い、既存証跡を保持。成功ジョブも出力ファイルとレシート・ハッシュを再検査。認証トークンや入力画像Base64をイベントへ入れない。
- app.py / auto_generate.py / reference_pipeline.py / face_body_fit.py / roadmap14_acceptance.py: アプリと総合試験の排他、解析・進捗・共通工程レポート・総合結果を原子的保存に変更。
- launcher/Program.cs: UTC・stdout/stderr区別・例外ToString、ログ保存IOException/UnauthorizedAccessExceptionを画面へ継続表示。GUI更新前にファイルへ記録。EXEの --check-log-write で実際にファイルと同名のディレクトリ作成を試行しエラー処理を検査。--check-package にjob_diagnostics.pyを追加。
- index.html: ジョブのログ保存失敗を画面の状態に表示。

## 検証
CI https://github.com/wakazo1985/vloid/actions/runs/48789060059
- Windows / Ubuntu 24.04 の各ジョブ成功。新規試験8件×2環境（置換失敗、解析例外、準備不足、再起動復元、破損/偽成功、ログ書込失敗、状態書込失敗、実子プロセスの強制終了によるファイルロック解放）。
- 既存ジョブ4件、総合受付4件、顔体型回帰9件、構文検査も各環境成功。
- Windowsランチャービルド・書込失敗自己検査成功。GUIの目視は未実施。
- 本体を含む Windows GUI package run 48788953566 成功。
- 全体回帰 run 48789060167 は確認時点で未確定。R02対象の個別検査合格と区別する。
根拠: https://docs.python.org/3.11/library/os.html#os.replace ; https://docs.python.org/3.11/library/msvcrt.html#msvcrt.locking ; https://learn.microsoft.com/dotnet/api/system.io.file.appendalltext?view=net-8.0

## 残件・範囲
R02の対象実装・個別検証は完了。全体回帰の結果は次工程着手時に確認。不合格ならR02へ戻す。MCP/AIの詳細応答、補助処理stderr、Player.logはR03。履歴一覧GUI、ポート変更後の過去ジョブの選択、受付拒否ジョブの取得、解析のみ/PSDのみの統一管理、ライブ表示、ZIP、所有子孫プロセスの停止はR04。OS強制電源断・ストレージ物理故障や、ユーザーのVRoid実機上の動作は保証しない。