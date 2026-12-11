# R04 — GUIログ・復旧・プロセス管理

- L11: index.html にブラウザー例外・Promise拒否・取得失敗の記録を追加。認証とOriginを検査する /ui-event へ送り、対象ジョブの ui-events.jsonl に保存。対象ジョブ未特定時は共通logs。通信自体が失敗した場合は画面にログ保存失敗を表示。UIメッセージ上限8000文字はブラウザーの診断転送上限。
- L12: diagnostic_export.py の履歴・64KiB末尾表示・診断ZIPを利用。ZIPは選択ジョブの入れ子のテキスト証跡と共通ログを対象、画像・モデル・PSD・生入力バイナリを除外。manifest.jsonにファイル名、元/出力サイズ、SHA256、除外、取得エラーを収録。共通ログは他ジョブの記録を含み得る。既知の秘密を除外するが、すべての個人情報除去を保証しない。
- L14: owned_process.py はWindowsのJob Object (KILL_ON_JOB_CLOSE) に待機中の専用Pythonを割り当てた後に本処理を起動。通常終了・中断・timeoutで所有子孫のみ終了し、WindowsのActiveProcesses=0を照合。割当失敗時は本処理を起動しない。Linuxは新規プロセスグループを使用し、強制終了時のWindowsと同一の保証はしない。既存のVRoidや無関係アプリを名前で終了しない。中断によって生成側のfinallyが飛ばされた場合、親側で専用labのログを回収する。
- L16: analysis_task.py により実解析・PSD分解も独立した所有プロセス内で実行する。GUIと工程14の総合検証は同一経路を利用。テスト用の注入関数は引き続き利用可能。解析のみ/PSDのみのジョブは3D成果物を公開しない。中断状態を永続保存し、旧結果を自動再実行しない。
- GUIの「処理を中断」ボタンは確認後に実行、未検証成果物は取得不可。中断完了まで実行中の表示と排他を維持する。Windowsパッケージ検査に新ファイルを追加。
- 参照: https://learn.microsoft.com/ja-jp/windows/win32/procthread/job-objects ; https://docs.python.org/3.11/library/subprocess.html 。独自のプロセス終了探索は使わずOSの所有機構を利用。

## 検証
- CI 48795753593 はWindows/Ubuntuで所有プロセス試験4件、ZIP/履歴等5件、既存UIジョブ4件、耐久8件（各OS21件）を合格。実子孫の停止、タイムアウト、正常終了、無関係プロセス維持を確認。実VRoid生成ではない。
- Chromium CI 48795870599 は追加した中断操作・中断後の出力制限・ブラウザーエラー送信を含め成功。模擬HTTP応答による試験。
- 追加の実HTTP認証/Originとログ秘匿、強制親終了時のWindows Job Object試験を登録。最新版 run 48796129952 と全体回帰 run 48796129877 は確認時点で未確定。Windowsパッケージ run 48796010753 も最終確認前。
- 制約: 実際のVRoidやOllamaのプロセス・ログ回収とWindows GUI実機操作はR09。PC電源断や親プロセス自身の強制終了時はログ回収処理を必ず実行できるわけではない。既存の永続状態を復元し未終了を中断扱いとする。R04は最終試験待ちのため未完了。

## 最終確認
CI 48796129952 両OS成功（Windows親強制終了試験を含む。UbuntuではそのWindows専用試験をskip）、全体回帰 48796129877 成功、Windows GUI package 48796010753 成功。R04の実装・自動試験ゲート完了。VRoid実機での動作確認はR09。
