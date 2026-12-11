# R05 — 1枚入力からの生成経路・ネイティブ出力修正（第一段階）

## 修正済み
- reference_pipeline.py / auto_generate.py: 1枚の正規化入力をinput.pngに限定し、受付時の元画像SHA-256と解析証跡、正規化画像のSHA-256・寸法・入力種別を照合。人物特徴点が皆無または不正ならAI・ネイティブ生成開始前に停止。写真はMediaPipeのx/y/z、イラスト顔はanime_worker.pyのx/y/scoreを検査。存在しない奥行き値を作らない。coverageで顔/身体の未検出、見えない面の推定・既存設定を区別。stage04-source-verified.jsonを保存。これは顔や身体の検出精度・全体の見た目の保証ではない。
- assembly.py / auto_generate.py: 工程05〜08をネイティブ書込後の再取得・後続工程との整合性確認に合格してから進捗に反映。失敗した段階を完了扱いしない。
- cold_validation.py: 旧セッションのget_status().pidとexit_vroidのPIDを照合し、新セッションのPIDが異なることを要求。実プロセスの存在は上流のネイティブstatus報告に依存し、OSの独立照合は未実施。
- テクスチャ再読込時に上流のstate_sha256/stack_sha256、bottom_to_top順序、region_id、image_id、export_texture_layerのlayerメタデータとファイル長・ハッシュを照合。画素に加えて元の識別子を保持することを要求する。IDが再生成される実機ケースは未測定のため、同一扱いで検査を緩和しない。
- native_output.pyの既存出力処理について、VRM 0.x/1.0の両形式を同じネイティブ模擬APIで試験する。実VRMを新たに作成した試験ではない。
- 公開元根拠: https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/agent/operations.js (Process.id); https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/texture_layer_state.py (metadata, state_digest, stack_digest); 同 agent/textures.js と vroid_mcp/texture_tools.py。既存公開生成・解析ライブラリを変更せず継続使用。

## 試験
- R05 focused CI 48797273276: Windows・Ubuntuとも成功。1枚入力5件、組み立て6件、cold検証4件、再編集4件、出力7件、画像解析契約3件、および固定API静的監査。計29件/OS。最新のstack digest追加後は run 48797374416。確認時点でcontracts (ubuntu-24.04):success / contracts (windows-latest):success。
- 全体回帰 48797374541 とGUIビルド48797366999は最終結果未確認。

## 残件
R01のD01〜D17について動的呼び出し分岐ごとの正常・異常応答の追加試験、R05のその他ネイティブ生成経路（顔・髪・衣装・装飾・テクスチャ）の照合/修正と回帰、再読込による識別子変化の扱い、OS独立PID照合。R05未完了。実画像からネイティブVROID/VRMの全生成・再編集・配信はR09で実機検証。
