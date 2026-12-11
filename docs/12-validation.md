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

## 第二段階 — cold reopen、ラスター保持、外部実ランタイム
- cold_validation.py: 読み直し前後でネイティブの全列挙リージョンについて画像ID、レイヤーID、順序、状態、RGBA画素のSHA-256を比較。専用copyの exit_vroid の graceful/stopped/PID を確認後、同じ保存VROIDを新しいMCPセッションの --model 引数で起動し、骨格・パラメーター・ラスターを照合。PID再利用の独立監視やVRoid実機での成否は未検証。
- native_validation.py: 最初の再読込前のラスター保持、身体・衣装の編集可能な値の試行と復元を追加。該当スライダーがない対象は試行しない。
- vrm-runtime-check.mjs / runtime_validation.py / setup-vrm-check.ps1: pixiv three-vrm 3.6.1、Three.js 0.186.0、Playwright 1.56.1 を利用し、ローカルChromiumで実VRMをGLTFLoader + VRMLoaderPluginで読み込み、表情モーフ、正規化骨格からraw骨格への回転伝播・復元、180フレームの実SpringBone更新と有限値を確認。全ての表情や各springの動作保証、描画・衝突・VTube Studio動作の保証ではない。VRMファイルハッシュを照合。Windowsの専用フォルダにNode依存とChromiumを置く。GUI配布ワークフローにmjsを追加。
- 根拠: https://github.com/pixiv/three-vrm/tree/v3.6.1 ; 同 packages/three-vrm/examples/basic.html、packages/three-vrm-core/src/expressions/VRMExpressionManager.ts。
- CI run 48774310930 job 149946109480 の構文・工程12の累計6件の個別検証ステップ成功。外部ランタイム初回 run 48774311014 はUbuntu 26.04非対応のためChromium導入失敗。ubuntu-24.04へ修正し run 48774402735 を起動。確認時点の結果: success。公式サンプル実検証とWindows実機でのVRoid生成・再読込は別。工程12の実装を追加したが最終受入れは未完了。
