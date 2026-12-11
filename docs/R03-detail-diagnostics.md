# R03 — AI・MCP・補助処理の詳細ログ

対象: L03〜L09、L15、L17。
- detail_diagnostics.py: UTC、job_id、call_id、送受信状態、例外詳細、実行時間、標準出力・標準エラーをローカルに保存。バイナリ・既知の認証値・長いBase64状文字列は除外する。任意形式の秘密情報の完全検出は保証しない。
- checked_mcp.py: 初回/再読込のMCPセッション開始・接続・終了、スキーマ取得失敗、送信引数・応答・拒否・例外の相関記録を追加。native errorの画面表示が短縮されても、取得済み応答をMCPログに保存する。
- face_body_fit.py: Ollama HTTP応答、異常JSON、HTTPエラー本文、要求設定、モデル、時間、応答に含まれる使用量を記録。画像Base64は要求ログに保存しない。
- app.py / review_fit.py / review_worker.py / hand_nail.py: イラスト解析、比較用検出、爪補助のstdout/stderr、終了コード、タイムアウト途中の捕捉出力を保存する。既知の機密・画像データは除外する。解析のみの共通ログはR04でジョブに統合する。
- auto_generate.py: Ollamaログをジョブ別に分離、モデル一覧から該当モデルのメタデータを取得（取得失敗も記録）。VRoid専用lab/runsの新規セッションのPlayer.log / bridge.jsonlを取得し、欠落をmanifestに記録。上流 bridge.py の run_directory と -logFile 引数を確認した。通常のVRoid Studioのログは対象外。実機での取得成功は未確認。
- runtime_validation.py / vrm-runtime-check.mjs: 失敗時のJSONとハッシュ、ブラウザ/モジュール要求エラーを記録。
- 新規試験6件: 秘密・画像除外、実子プロセス非ゼロと長いstderr、実タイムアウト部分出力、セッション接続拒否、専用ログ収集範囲、HTTPエラーと不正JSON。
- CI 48792097119 および最終変更後の 48792221817: Ubuntu個別試験合格（既存MCP/顔体型回帰を含む）。Windows個別試験、全体回帰 48792221731、GUIビルド 48792221945 は確認時点で未確定。実際のVRoid/Ollamaでのログ取得・動作は未検証。
- 参考: https://docs.python.org/3.11/library/subprocess.html ; https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/bridge.py
- R03未完了。Windows・全体回帰の確認、欠落/保存エラー経路、実SDK再試験、補助処理の全経路および機密除外の追加確認が必要。R04のGUI一括ZIP・ライブ表示・子孫停止には移行しない。


## 追記：R03追加修正と検証状況
- 固定上流 bridge.py:126,180,575-576 のログファイル名・run_directoryを照合。新規専用runのログを収集し、ファイル単位の欠落・書込失敗とrun件数もmanifestに残す。実機での実ファイル収集はR09。
- MCPセッション全体に相関IDを追加。各記録にprogress.json、または受付時のjob-state.jsonに基づく工程番号を追加。Ollamaの公式 /api/version、/api/tags、/api/chat に従い版・モデルdigest・使用量を記録する。重複メタデータ要求は除去した。https://docs.ollama.com/api/tags ; https://docs.ollama.com/api/chat
- 直前版CI 48792221817 はWindowsとUbuntuの両ジョブ成功を確認。追加試験（工程番号、相関ID、欠落ファイル）を含む7件の最新版試験は run 48792793421、全体回帰は run 48792793837、最新版ビルド/実SDKは run 48792564839 / 48792564733。確認時点で未確定のためR03は未完了。


## 最終判定
最新版のWindows/Ubuntu個別7件 run 48792793421、全体回帰 run 48792793837、実SDK run 48792564733、Windows GUI package run 48792564839 はすべて成功確認。R03の実装・自動試験ゲート完了。実際のVRoid/Ollamaのログ受入れはR09で未実施。
