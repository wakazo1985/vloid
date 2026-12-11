# 工程12 — 表情・骨格・物理演算・再編集の検証（第一段階）

- native_validation.py: 工程11の保存ファイルと出力先のSHA-256を確認した後、専用コピーで表情定義・形状/色/衣装パラメーター・髪統計・髪物理設定・アクセサリー設定・一般設定を収集する。
- list_expressions / list_parameters(domain=expressions,scope=...) / preview_expression を利用し、各定義をプレビュー撮影する。ニュートラルの反復画像との差を記録し、プレビュー解除後の画像と設定を照合。画像差の有無は表情の意味的な正しさや実際のVRMアプリでの動作を証明しない。
- capture_body_reference による骨格・体/顔/手/足のメッシュ・スキンウェイトを取得し、上流が検証したファイルのハッシュを照合。保存されたモデルの読み直し後に数値と構造を比較する。再読み込みでIDや順序が変わるケースは未検証。
- list_hair_bone_groups / list_parameters(domain=hair_bones) から既存髪物理グループの BoneCount、SpringRootRate、Stiffness、Gravity、ColliderRadius を取得し、非永続の生成設定を除外。読み直し後の保持を確認する。物理シミュレーションの動きは未検証。
- 専用コピーに限定して open_character を呼ぶ。新トークンと読み戻しを確認してから顔スライダーを2%の範囲で試行し、元の値へ復元、別名VROIDへ保存しCRCを検査。成果物の元VROIDは上書きしない。
- auto_generate.py に組み込み、未確認の場合は生成成功を返さない。工程11で既にコピーされたファイルは調査用に残る。stage12-validation.json と撮影・骨格証跡を保存。
- tests/test_native_validation.py の4件をCIに追加。正常な模擬再編集、再読込での形状不一致拒否、数値・構造比較、永続設定の範囲検査。run 48773314151 の該当ステップは確認時点で未確定。
- 根拠: https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/body_reference.py ; 同 agent/parameters.js、runtime_capture.py、runtime_edit.py、tools/TOOLS.md。
- 残件: 別プロセスからのcold reopen、VRM外部ランタイムによる表情・骨格駆動・動的spring挙動、テクスチャの全レイヤー保持、複数パーツの再編集プローブ。実機での上記機能は未実行。工程12は未完了。
