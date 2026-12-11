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
