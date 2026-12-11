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
