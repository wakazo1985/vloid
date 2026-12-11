# 工程10 — 元画像との自動比較・誤差修正（第一段階）

- review_worker.py は工程04の実際の解析関数を別プロセスの既存環境から再利用し、MediaPipe 478/33点およびアニメ用28点を取得する。既存解析結果の保存はオプション化。
- review_fit.py は公開元の capture_review で front/full_front/full_side/full_back の4方向PNGを取得し、元のモデルID、baseline_id、ハッシュを確認。元画像との比較には正面のみを使用し、側面・背面は証跡として保存。正面以外の参照の正確な姿勢補正は未実装。
- 画像の実幅・高さを用いてランドマーク距離を画素換算し、基準距離で正規化する。共通する観測可能な距離比のRMSEを比較。顔の尺度・左右非対称、身体の可視性・左右の体幹距離を簡易検査する。完全なカメラ較正や本人類似度、画質評価ではない。
- 同じ基準撮影による再撮影で誤差のばらつきを測定。Qwenが選んだ最大4個の顔または体型のスライダーについて、変更幅をネイティブ全範囲の15%以内に限定。対象の誤差が0.002か反復差の2倍の大きい方を超えて減少し、他の測定対象を悪化させない場合のみ採用。
- 不採用時は元の値を set_parameters で復元し、全取得対象のパラメーターと再撮影で再照合。未知の変更や未確定書込み等の異常は生成を停止する。異常時の自動復元は未保証。
- 組み立て後、既存保存出力前に接続。stage10-correction.json と全撮影PNG、レビューJSONを保存。ランドマーク不足時は当該対象を skipped とする。未測定のまま reviewed になる場合もあり、改善や品質合格を意味しない。
- tests/test_review_fit.py の7件: スケール・並進不変性、観測不足、採否判定、変更範囲、予期しない変化、改善採用、悪化復元。CI run 48767350560。模擬ネイティブ応答を用い、実機生成とは区別する。
- 公開元 https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/runtime_capture.py
- MediaPipe公式 https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker および https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker

## 残件
髪型・衣装・アクセサリー・色・UVの個別誤差測定と修正、複数反復による収束、写真とアバター間の検出精度、視点や姿勢差の較正、実機での改善・復元の確認。工程10は未完了。

## 第二段階 — 領域比較と反復修正
- 前回のCI run 48767350560 の工程10テスト7件は合格。
- review_regions.py と review_worker.py: 工程04のMediaPipe multiclass segmentationを元画像とネイティブ正面画像に再適用し、髪・衣装・顔肌・身体肌のマスクの外接矩形比、充填率、Pillow ImageCms のLab符号化チャンネル中央値を比較。信頼度0.7未満、切れた領域、画素不足、共通姿勢の方向一致が不足する場合は未測定。Lab値は色の代理指標でDelta Eではない。
- appearance_fit.py: 髪の既存ガイドScale、衣装の既存floatスライダー、単一色で復元可能な髪全体色に限定して小規模な修正を行う。再撮影による誤差低下、他の測定値の悪化、ネイティブ値の読戻し、構成グループと毛束統計の検査を行い、採否と復元を記録する。異常は停止。顔・身体は最大3回、外観は最大2回の試行（改善しなければ早期停止）に変更した。上限はアプリ側の設定で、収束保証ではない。
- tests/test_appearance_fit.py 5件追加。実際のPillow/SciPy演算と人工マスク・姿勢・提案値を検証する。ネイティブ実機・全体フローの成立は未確認。
- 公式資料: https://developers.google.com/edge/mediapipe/solutions/vision/image_segmenter および https://pillow.readthedocs.io/en/stable/reference/ImageCms.html
- 残件: アクセサリー個別の識別・比較、衣装柄やUVの対応点比較と修正、肌・衣装の色の自動修正、実機の髪/衣装修正と復元、視点較正・実際の精度測定。工程10は未完了。

## 第三段階 — ラスターとアクセサリーの修正
- 前回の全体CI run 48768125979 は成功。工程10の累計12件の個別テストを含む。
- review_regions.py: 衣装・髪の有効画素から16×16のマスク付き明度分布を取得し、平均を除いた共通セルの誤差を測定する。照明や姿勢に依存する代理指標で、UV対応の証明ではない。
- raster_review.py: FaceSkin、BodySkin、衣装の正確な編集領域と既存可視ラスターを選び、公開元 recolor_texture_layer を強度0.25で試行する。衣装柄は既存のVLOID mapped artworkレイヤーの opacity を最大0.15変更。set_texture_layer_state を使用。書込み前のPNGとレイヤー状態を保存し、悪化時は元のPNGまたは不透明度を復元、実画素と状態・順序を再照合する。完全なUV再投影ではない。
- accessory_review.py: list_accessories の実インスタンスから一つ選択。AIが提案する対応矩形を固定し、scikit-image structural_similarity による画像差を計測。位置1cm、回転15度、拡縮10%以内の単一ネイティブ制御のみ試行。悪化時に元の値を復元。独立したアクセサリー認識モデルではなく対応はAI推定で、見えない部品は対象外。部品形状の新規生成はしない。
- auto_generate.py に両処理を接続。共通姿勢・領域・対応の不足時は未測定または見送りとする。予期しないネイティブ状態は処理停止。
- tests/test_raster_accessory_review.py の追加5件（実SSIM・柄の指標・レイヤー状態・計画・位置上限）。CI run 48770185405 の該当ステップは合格。構文検査成功。模擬/演算テストと実機での修正成功は別。
- 残件: UV模様の全面再投影、複数アクセサリーの独立対応、完全な視点/姿勢較正、全体の実機品質およびQwen実推論。実装対象の一部は代理指標のみで、最終テストの成否と品質を混同しない。
