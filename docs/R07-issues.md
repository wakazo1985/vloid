# R07 固定30項目

完了条件: 各項目の根拠・実装・必要な検証を確認し、未確認を合格としない。公開サンプルの不合格は生成モデルの不合格と区別する。R09の実機総合検証を前倒ししたことにはしない。

| ID | 項目 | 状態 |
|---|---|---|
| 07-01 | 全頂点変形 | automated_pass — 公開VRM両形式 |
| 07-02 | 複合関節 | automated_pass — 公開VRM両形式 |
| 07-03 | 可動範囲と変形破綻 | partial — 12個別回転・4複合角度・全三角形の面積崩壊検査、解剖学的上限は未認定 |
| 07-04 | 未割当ウェイト | implemented |
| 07-05 | ネイティブ骨格照合 | native_unverified |
| 07-06 | 髪SpringBone個別照合 | native_unverified |
| 07-07 | 髪メッシュ所有関係 | native_unverified |
| 07-08 | 衣装個別照合 | native_unverified |
| 07-09 | 装飾個別照合 | native_unverified |
| 07-10 | 静的対象の除外根拠 | partial — exact isolated removal + common rigid humanoid binding; static hair intent unresolved |
| 07-11 | 揺れ対象のSpringBone欠落 | implemented — native BoneCount / export ownership mismatch gate |
| 07-12 | Collider未割当判定 | implemented — optional collider requires full tested mesh evidence |
| 07-13 | 共有骨格制御 | partial — isolated geometry corroboration required |
| 07-14 | VRM0 Collider貫通 | sample_failure |
| 07-15 | VRM1 Collider貫通 | sample_failure |
| 07-16 | VRM0メッシュ交差 | sample_failure |
| 07-17 | VRM1メッシュ交差 | sample_failure |
| 07-18 | 自己交差 | implemented |
| 07-19 | 内部貫通 | partial — all connected component probes against closed shell; open/open unresolved |
| 07-20 | 初期交差判別 | partial — proper interior crossing/containment rejected; contact intent not certified |
| 07-21 | 全フレーム交差 | automated_pass — 両形式720動的フレーム実行確認。生成工程への適用追加 |
| 07-22 | 髪修正制御 | implemented |
| 07-23 | 衣装装飾個別修正 | native_unverified |
| 07-24 | 形状起因交差修正 | partial — native hair guide, garment, accessory placement; arbitrary mesh geometry not supported |
| 07-25 | 候補取りこぼし | partial — 全制御ラウンドロビン、複数幅、未試行ログ、時間上限あり |
| 07-26 | 調整幅と揺れ維持 | partial — displacement + rotation retained; limits still provisional |
| 07-27 | 完全復旧 | partial — pre-edit CRC/hash checkpoint and recovery reopen; native execution not verified |
| 07-28 | 貫通解消実証 | native_unverified |
| 07-29 | 未照合時の合否 | implemented |
| 07-30 | 時間・タイムアウト | automated_pass — 物理/交差336→1.99秒、449→5.05秒。全720動的フレーム17.23/59.47秒。Windows実機計測はR09 |

implemented = コードあり・最新CI未確認。native_unverified = 実機未確認。partial = 一部対応。sample_failure = 公開モデルで不合格観測。open = 未解決。

## 確認済み試験
- e2c4337a: https://github.com/wakazo1985/vloid/actions/runs/48821056232 — 23/23 unit, VRM0/1実モデルの構造・駆動試験合格。貫通ゼロを意味しない。
- https://github.com/wakazo1985/vloid/actions/runs/48821056179 — Windows/Ubuntu契約試験合格。
- automated_pass は記載の自動検査のみ合格。native_unverified を変更しない。

- 4cff508f: https://github.com/wakazo1985/vloid/actions/runs/48823636470 — 24/24単体、両形式720動的フレーム試験実行成功。両公開モデルとも貫通・新規交差あり。

- 3a4fd769: https://github.com/wakazo1985/vloid/actions/runs/48826386637 — 両形式・全フレーム実行成功。https://github.com/wakazo1985/vloid/actions/runs/48826386789 — Windows/Ubuntu契約試験合格。
- 4b8ca197: https://github.com/wakazo1985/vloid/actions/runs/48826004445 — 修正前VROIDチェックポイントと髪ガイド位置設定経路の契約試験合格。

- 0bc1ea3d: https://github.com/wakazo1985/vloid/actions/runs/48829402598 — Windows/Ubuntu契約試験全件合格。復元統合試験の不合格を修正。衣装・装飾・髪の除去とチェックポイント復元を模擬APIで検証。実機の証明ではない。
- 477b4cec: https://github.com/wakazo1985/vloid/actions/runs/48826786265 — 両形式全フレーム検査全ジョブ合格。https://github.com/wakazo1985/vloid/actions/runs/48826785379 — 両OS契約試験合格。

## 検証範囲の区別（原ロードマップ準拠）
R07の規格・構造・駆動試験とR09のWindows実生成・映像受入れを分離する。07-14〜17の公開サンプルの既存交差を修正したとは主張しない。配布元のVROIDを持たないサンプルは検出器の試験対象であり、元VROID修正の受入れ対象ではない。07-05〜10、13、23〜24、27〜28等のネイティブ動作は実生成での証拠をR09で取得するが、未検証の状態は維持する。R07の実装不足（静的髪の意図判定・一般形状修正・試行制限等）をR09へ単純移管して完了としない。最終出力の同一性・設定照合の追加修正は再試験が必要。
