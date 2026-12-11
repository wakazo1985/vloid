# R06 表情・顔トラッキング対応修正（第一段階）
- VRM 0.xの名称は固定版three-vrmのVRMExpressionLoaderPlugin.v0v1PresetNameMapに従って読み替える。0.xの母音・両/左右まばたき・感情4種の計12、1.0はsurprisedを含む13をVLOIDの必須受入項目とした。VRM規格そのものの全モデル必須条件とは区別する。
- vrm-expression-check.mjsを追加し、実際のthree-vrmのexpressionManagerで0→0.5→1→0を駆動。二値表情の閾値は固定版の実装に従う。全必須表情で非零のモーフ変化、POSITION頂点変位、有限値、復元を要求。左右blink・5母音の変形が区別できるかを検査する。頂点変位はローカル座標の計測であり、口/左右眼の解剖学的な正しさまでは証明しない。
- 感情×母音aa×blinkの同時駆動を0.5/1で試し、overrideBlink/overrideMouthの意図的抑制と混合結果、復元を照合する。expression型LookAtではoverrideLookAtの混合も検査。骨型は左右眼の実回転、expression型は上下左右の実モーフと選択された方向を確認。非単位quaternionによる角度誤判定を公開モデルで発見し、比較用コピーを正規化した。モデル自体の骨格やモーフを変更する処理ではない。
- vrm-runtime-check.mjsとruntime_validation.pyを接続。必須項目の一部だけで合格させる従来判定を廃止。診断JSONに各試験結果を記録し、不合格モデルは従来のジョブ出力ゲートで公開しない。setup-vrm-check.ps1に検証モジュールの配布を追加。launcherのパッケージ検査に追加。
- 参照: https://vrm.dev/vrm1/expression/ ; https://vrm.dev/univrm1/vrm1_tutorial/lookat/ ; https://github.com/pixiv/three-vrm/tree/v3.6.1/packages/three-vrm-core/src/expressions ; https://github.com/pixiv/three-vrm/tree/v3.6.1/packages/three-vrm-core/src/lookAt 。既存公開ランタイムを使用し、顔トラッキングエンジンを新規作成していない。

## 検証証跡
- CI 48802486303: 実three-vrmクラスを利用した6試験合格。実VRM1公開モデルでは視線復元の判定誤差が発覚し、修正した。
- CI 48802831955（d6389dc77a8308a511d8f81da836794608751ad3）: 8試験全件合格。実際の公開VRM1_Constraint_Twist_Sample.vrmをChromium/three-vrmで読み込み、facial.passed=true、failures=[]。全13必須表情、混合10試験、左右blinkの区別、四方向のbone型LookAt、POSITION頂点変位・復元合格。模擬生成されたVLOIDのモデルではない。
- 最新追加のexpression型LookAt混合・厳格な公式サンプルゲートを含むCI 48803207932と全体回帰48803208149は確認時点で実行中。実機でのカメラ/マイク駆動、実生成VRM0.x/1.0、ネイティブ定義の欠落が実際に生じる場合の修正、顔の部位別の変形・干渉の視覚的確認は未完了。R06を完了扱いにしない。実機検証はR09。

## 第二段階：表情定義と部位別証跡
- native_output.py: 上流vrm_inspect.pyのpreset配列をVRM0.x/1.0別に照合し、必要12/13定義の不足や重複をネイティブ出力段階で拒否する。欠落した定義をVRM側だけで勝手に補う処理は追加しない。実VRoidの欠落が判明したときはR09の証跡を根拠にネイティブ側修正を行う。
- native_validation.py: 上流preview_expressionの実際の契約に合わせ、既知の表情IDに限ってプレビューで変形が観測されなければ停止。未知のIDを順番で割り当てず記録。実機の表情IDは未確認。
- vrm-expression-check.mjs: Three.js Mesh.getVertexPosition（モーフとスキニング反映）を使い、左右眼球骨の位置を基準とした空間領域別変形の証跡を保存。眼球骨欠落時は未計測。公開VRM1モデルの左右/両目の3検査は合格、母音5検査の口領域推定は不合格。既定の幾何学的閾値が解剖学的に正しいことは確認されていないので、都合よく緩めず診断項目として残す。このproxyの合否は顔の部位の確定診断ではなく、ランタイムの重み・頂点変形の合否とは独立。解剖学的検証を完了としない。
- vrm-runtime-check.mjs: Three.js WebGLRendererで全必須表情および中立前後を同じ正面カメラで512×512 PNGに保存し、stage12-face-evidenceに格納。VRM0.xは-Z、1.0は+Z方向から撮影。顔画像の出力有無、名前、個数、ハッシュ、寸法をruntime_validation.pyで検証し、不足時に公開しない。画像が生成されたことは目視での表情品質の確認とは異なる。画像はローカルに保存する。通常の診断ZIPでは画像を除外する既存仕様を維持。
- 公開資料: https://threejs.org/docs/pages/Mesh.html ; https://vrm.dev/api/coordinate/ ; https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/agent/parameters.js 。
- 48803207932と全体回帰48803208149は成功。presetの欠落/重複試験を含む48803925358はWindows/Ubuntu成功。公開VRM1実読み込み・10件のthree-vrmテスト・顔PNG15枚の厳格ゲート48804677461成功。目の位置判定3/3、口の推定判定0/5は48804123164のログ参照。最新Python契約検査48804746022、全体回帰48804745884、GUIビルド48804639801は確認時点で未確定。生成モデルにおける顔部位の正確な動作、カメラ・マイク実機、VRM0実ファイルの検証は未完了。R06は未完了。
