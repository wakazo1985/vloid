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

## 追加修正・検証（R05第二段階）
- face_body_fit.py / outfit_fit.py / hair_detail.py: 固定上流 agent/parameters.js と tools_parameters.py のページ契約を確認。共通 list_scoped_domain に統合し、domain/scope/model token、totalの安定、連続offset、重複ID、完全な取得を検査する。categoryは上流の応答に存在しないため、応答に架空のcategory項目を要求しない。
- cold_validation.py / native_validation.py: regionとimageのIDが変わったとき、同一のnative_type、part、ネイティブimage_bindingsから一意に対応付けられる場合のみ再列挙して照合する。レイヤー順序・メタデータ・RGBAハッシュを比較し、変更されたIDを報告する。対応が曖昧なものは停止。セッション内再編集は従来どおり厳密ID比較。上流の agent/textures.js のGetAllTransferableIdsInTransferableGroup、GetEditableImagePathsForTransferableQuery、list_texture_regions を根拠とする。実機でID変化が発生した事実はまだ未確認。
- process_identity.py: psutil 7.2.2を固定。OS側でPID・作成時刻・exeが専用lab/app以下のVRoidStudio.exeであることを確認。旧プロセスが終了したことを確認後、新しいPIDの実体を照合する。実際のPython子プロセスで識別・終了確認・別アプリ拒否試験を実施。実VRoid確認はR09。公開資料 https://psutil.readthedocs.io/stable/ 。
- tests/run_r05_dynamic.py: 実際の製品コードが模擬APIに渡した名前・引数を呼出位置別に観測。静的監査で抽出される動的16箇所すべてを要求。元D01とD04の共通化により17→16。scope有無・hair category・body/makeup・baseline有無も必須。欠落、未知引数、非JSON値、未通過箇所をエラーとする。R01のD01〜D17に相当する呼出位置を網羅するが、上流実プロセスへのネイティブ書込を保証する試験ではない。
- tests/test_r05_remaining.py、test_hair_detail.py、test_texture_fit.py、test_texture_detail.pyに正常・異常応答、preview不一致、パラメーター未確定、変形試行と復元、異なるモデルtoken拒否、ID対応の失敗を追加。足爪試験の変数名衝突による失敗（48799944364, 48800151935）は21742977d61bd2e14ff698ca7b1a4241efc673caで修正。再試験合格。
- 最終focused run 48800686466（ea790ab76be7dd55896d8cf1136b213603e88219）: Windows・Ubuntu両方成功。各99件の動的トレース試験、16/16箇所、未知/欠落引数・未通過0。両OSのOS識別・再読込・出力・生成契約個別試験合格。以前のR05第一段階全体回帰48797374541も成功。最新版全体回帰48800686464は確認時点でPortable runtime and actual model load実行中。最新全体回帰の合格確認前につきR05は未完了。実画像からの完全なネイティブ生成、実機のテクスチャID変化、実VRoidのOS照合、配信動作はR09で確認する。

## 最終回帰確認
48800686464 の全ステップ成功を確認。R05自動試験ゲート完了。実機でのフル生成・配信はR09。
