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
| 07-10 | 静的対象の除外根拠 | partial — exact isolated removal + common rigid humanoid binding; rigid head binding + native group absence + isolated removal/restore evidence; other hair remains unclassified |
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
| 07-24 | 形状起因交差修正 | partial — native placement, guide/accessory scaling and bounded clothing/accessory morph; arbitrary geometry not supported |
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

## 2026-12-14 追加修正（R07継続）
- 07-21/07-28/07-29: feba1463 — 最終再計測が mapping（設定照合専用）になっており rig/衝突結果が存在しないため、正常経路まで失敗する問題を修正。physics-full に変更。mapping は個別IDの照合だけに使用し、実際の出力形式を模した回帰試験を追加。外部ランタイム全ジョブ 49195196754・両OS契約 49195196766 合格。
- 07-18/07-20/07-29: f0cdfd54 — 初期自己接触がある場合に後続の内部自己交差を見逃す問題を修正。既存 three-mesh-bvh ExtendedTriangle/bvhcast を利用し、初期・動的の厳密交差を別計測、合否判定と修正候補の非退行条件へ反映。外部ランタイム全ジョブ 49195364485・両OS契約 49195364499 合格。公開サンプルの貫通を解消したとは扱わない。
- 07-21/07-29: 6176d064 — 720動的フレーム＋中立1フレーム、メッシュ一覧から算出した全対象ペア・自己交差行と各観測の欠落/重複を拒否。実際の生成中の試行と最終検査で必須化。両OS契約 49195600332 合格。VRM1実モデル全フレーム証拠検査ジョブ 151340666066 合格、VRM0は確認時点で実行中。
- 07-25/07-27/07-30: 7f59feb5 — 改善した同一ネイティブ制御の後続候補が無条件に除外されていた問題を修正。候補の絶対値は維持し、実際の保持値から再調整可能にした。複数変更の逆順復元を試験。900秒は試行開始の制限であり実行中操作・復元を含む厳密な上限ではないとログに明記。Ubuntu契約ジョブ 151340988145、Windows GUI package 49195698333、VLOID checks内のR07ゲート/物理修正単体テスト合格。残りのCIは確認時点で実行中（49195698237、49195698341、49195698239）。
- 30項目を一括完了にしない。静的髪の意図、任意形状の修正、解剖学的可動範囲、ネイティブ実出力・実修正証拠等は未解決/未検証を維持。main未統合。R09実機総合受入れとは区別する。

## 2026-12-14 R07 ロードマップ規定の自動検証結果
対象コード: 15381c03f00f8910e9722e205037e44a496c6db4。
- 0c58a628: 髪ガイド・装飾のネイティブ拡縮、衣装・装飾の範囲付き形状制御、トポロジー・ウェイト・コライダー形状/所属の照合を追加。
- 15381c03: 形状変更のみの回帰試験入力を修正。頭部に剛体固定され、ネイティブ骨グループが存在せず、個別除去・復元が確認された髪だけを静的対象として分類する経路を実装。
- 外部ランタイム全ジョブ 49197425205 合格。VRM0/1で動的720フレーム＋中立1フレームを網羅。VRM0: 124対象ペア・8自己交差対象、VRM1: 23対象ペア・2自己交差対象。両モデルで構造・駆動、非有限値0・新規三角形面積崩壊0を確認。公開モデルの既存/動的貫通は検出されたままであり、無貫通とは判定しない。
- 両OS契約 49197425194、Windows GUIビルド 49197425232、詳細診断 49197425271 合格。全体回帰 49197425227 のR07ゲート・物理修正試験も合格。全体回帰の残りは確認時点で実行中。
- 元ロードマップのR07合格条件（規格/構造と駆動試験、非有限値・変形破綻なし）は上記自動検証範囲で達成。実生成のネイティブ対応・貫通解消・映像・実機受入れは既存R09条件に従い未検証のまま維持する。任意形状への無制限な修正能力、開放面の内部定義、解剖学的上限の認定は今回の試験から主張しない。未確認モデルの出力合格判定は従来通り拒否する。固定30項目の未検証・制約は消去しない。

追記：全体回帰49197425227は2026-12-14 11:22:43 JSTに成功終了。対象コード15381c03からの統合準備差分は文書のみ。公開サンプル貫通・ネイティブ未検証・対応範囲の制約は上記の通り保持する。
