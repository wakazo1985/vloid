# 工程11 — VROID・VRM出力

- native_output.py: 工程05〜10の同一専用コピーを直接保存。AIによる保存/出力ツール選択を廃止。save_as、export_vrm を決まった順序で実行し、現行モデルのトークン、実ファイルのパス、バイト数、SHA-256を照合する。
- VROIDは実ZIPとCRCを検査。VRMは上流のネイティブコンテナ検査に加えて tools/vrm_inspect.py を別プロセスで実行し、タイトル・形式・ハッシュ・必要構造・骨格・表情・参照を確認する。髪グループがない場合のみ spring 不在を許容する設定。完全なスキーマ検証・エンジン受入れ・動作品質を保証しない。
- 保存前の4方向撮影、保存前後の形状パラメーター・グループ型別件数・髪統計を比較。出力先に既存ファイルがある場合は拒否し、2ファイルのコピーの途中で失敗した場合は今回作成分を除去する。ネイティブ側の失敗ファイルは調査用に残す。
- 出力は従来通り VRM 1.0 を既定とし、関数には0.x指定も用意。UI選択は未実装。VRoid公式は .vroid と .vrm が別形式であり、VRMをVRoid Studioで直接編集できないと説明している。
- 根拠: https://vroid.pixiv.help/hc/ja/articles/15760756822297 ; https://vrm.dev/vrm/gltf/format/ ; https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/runtime_ordinary.py ; 同 runtime_edit.py、vrm_export.py、tools/vrm_inspect.py。
- tests/test_native_output.py の6件（正常な模擬フロー、ハッシュ不一致、検査失敗、上書き拒否、空ZIP拒否、コピー失敗時復元）。CI run 48771624912 は構文検査合格、該当テストステップは6件を含め合格（job 149936935382）。実VRMを生成したテストではない。
- 残件: 実機での保存とVRMエクスポート、別セッションからのVROID再読込、VRMの外部アプリ・表情・骨格・物理挙動は未検証。再編集・動作確認は工程12、総合実機検証は14。

- Pydantic AI v2.80.0 の MCPToolset コンストラクターの実ソースを照合し、長時間ネイティブ出力に対する引数を read_timeout=1200 に修正（fe35c8416f71bbcda1285bf7911b21c08f9292a1）。コンストラクター生成もCIの検査対象に追加。修正後のCIは確認時点で実行中。

最終追試: run 48771781507 全体成功（MCPToolset構築検査を含む）、GUI package run 48771781628 全体成功。実ネイティブファイル生成は未確認。
