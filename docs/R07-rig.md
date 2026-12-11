# R07 進行中
固定 three-vrm v3.6.1 / three 0.186.0 を使用する。物理・衝突ソルバーを新規作成しない。
- 既存の公開VRM1サンプルの骨格・スキン・全spring駆動/収束は旧コミット b4daf934 のCI 48807147299 で確認。
- 生成成功ゲートとWindows配布への接続を e5b8dc88 で修正。新版CIを別途確認する。
- colliderMatrix / calculateCollision / initialLocalChildPosition を上流ソースに照合。フレームごと、jointごと、colliderごとの距離・非有限・1mm超の貫通を記録。VRM0末端の仮想tailにも対応。1mmは診断用暫定閾値であり、メッシュの貫通なしを意味しない。
- native hair physics / hair geometry / accessory / clothing inventory と出力チェーンを同一レポートに保存。IDを推測で結びつけない。未分類、未照合、静的除外根拠不足は未確認。
- 上流: https://github.com/pixiv/three-vrm/tree/v3.6.1/packages/three-vrm-springbone/src
- 残件: collider実測CI、native-export対応証拠、メッシュ貫通検査、VRM0試験、統合回帰。R07未完了。

## 追加調査と修正
CI 48808826355: 16/16テスト合格。公開VRM1サンプルの計測では最大6.689714mmのspring tail collider重なりを観測。メッシュ貫通とは別。測定時に上流のupdateWorldMatrixを明示呼び出し、最悪フレームを保存。生成時に実測貫通を検出した場合は証跡保存後に失敗とする。既存の公開サンプルを勝手に書き換えない。
VRM0: UniVRM公式リポジトリのAliciaSolid_vrm-0.51.vrmを固定コミット0c9d3359、Git blob a5aac1fbで取得する独立CIを追加。旧形式の結果は未確定。
