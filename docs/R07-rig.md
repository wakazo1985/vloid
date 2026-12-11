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

## Mesh intersections
CI 48809497032: both official VRM1 and VRM0 samples passed the rig/motion checks. Collider overlap remains (VRM1 6.689714mm; VRM0 2.282531mm). No changes to samples or relaxation of threshold.
Use three-mesh-bvh 0.9.8 StaticGeometryGenerator and MeshBVH.intersectsGeometry with actual posed world-space geometry. All cross-mesh pairs influenced by a spring node are sampled at neutral and five frames for each of three pose drivers. Baseline intersections and newly observed intersections are separate. No claim of complete mesh collision certification; containment, same-mesh self intersections, unsampled frames and native ownership still need evidence.
Upstream: https://github.com/gkjohnson/three-mesh-bvh

## Motion peak / control comparison
CI 48811398556 sample job 150075411763: 18/18 unit tests passed; actual VRM1 23 mesh pairs, 5 neutral intersecting pairs, 4 newly intersecting pairs (Hair vs Face_2/4/5/7). Previous frame choices were mostly near zero pose. Add peak motion frames 15,45,75,105 and same-pose reset-spring controls; 55 total snapshots (1 neutral + 27 dynamic + 27 controls). Reject newly intersecting output after saving detailed evidence. No automatic adjustment of native hair group settings without confirmed identity. The pinned upstream capture_body_reference only captures Body/Hand/Foot/Face renderer geometry, so full hair/accessory native mapping remains unverified. Public sample intersections are diagnostic failures, not evidence that a user-generated model was repaired.

## Native correction path
Add bounded empirical native hair stiffness trials before final save/export. Use pinned MCP list_parameters/set_parameters/export_vrm, verify exact native ID and readback, retain only a trial with no detected collider/new mesh intersection and at least 50% of each initial joint's measured motion. At most four individual +10%-of-range stiffness trials; failed candidates restore original value; no VRM patching, no spring removal. A clean baseline skips edits. Trial reports remain distinct from final cold-reopen/VRM verification. Limits are provisional conservative trial policy, not a guarantee of optimal physics. Native VRoid execution and successful repair remain unverified until R09; unresolved cases fail explicitly.

## Native trial evidence and remaining gate
CI 48812312561: 19/19 Node tests passed, 55 snapshots per model, VRM1 23 pairs/4 new intersections (all dynamic-only in sampled controls), VRM0 124 pairs/11 new intersections (some also in reset controls), zero measurement errors. CI 48812777874 initially reported physics_repair and R07 gate unit steps successful; full workflow was still in progress.
Require actual exported stiffness changes with identical joint identity and no changes to other exported spring settings before accepting a candidate. Use native_validation.collect/same to verify all recorded persistent native values before trial, after write, after rollback, and before final export. This is empirical evidence of control effect, not a complete mapping of hair groups to exported nodes. Keep actual generated-avatar repair and complete target ownership as open R07 requirements; no simulated success is counted as native execution.

## Cumulative correction
CI 48813216813: Windows and Ubuntu passed 7 native repair unit tests, 9 gate tests and contract suite. Replace single-change all-or-nothing trial selection with a bounded eight-trial cumulative search. Intermediate settings may be retained only when measured collision metrics improve without any new/worse pair or joint, preserving motion and identical measurement coverage; if the final gate is unresolved all retained changes are rolled back in reverse order. The maximum of eight trial exports is provisional, not an optimized limit. Real VRoid behavior is not established by fixtures.

## Final automated scope and blockers
CI 48813634920 passed both OS native contract suites; Windows GUI package 48813635197 passed. Exported mesh/joint/chain association now derives from actual runtime object identity, ancestry and positive vertex weights, not names. Record rigid/unassociated mesh evidence without inventing native static exemptions. Cumulative trial final acceptance also requires identical measurement coverage and non-regression, even if aggregate quality says clear. The existing upstream native body capture deliberately omits hair/accessory skeletons; no Windows VRoid instance or generated native model is accessible in this session. Remaining R07 blocker: real native-to-export ownership/exemption evidence and successful native correction; do not close R07 on public sample or mock tests. R09 retains actual camera/streaming acceptance. Stop adding arbitrary thresholds or repeating unchanged diagnostics; next useful evidence is the native correction trial logs from a real generation, or an upstream supported full identity capture.

## Native clothing/accessory/body correction route
Pinned MCP agent/parameters.js GENERAL_LAYOUT explicitly exposes SpringBonePropertyEditor ErrorReduction and ClothingParameterSet/AccessoryParameterSet/BodyParameterSet Amplitude. Add exact-ID native correction candidates for these controls, in addition to hair stiffness, without setting amplitude to zero. Accept only measured export settings changes, preserved motion, unchanged coverage and per-target non-regression. Record observed control effects in final diagnostics. The actual native API-to-export behavior still requires the Windows VRoid trial; general controls are aggregate and not proof of per-accessory ownership. No claim of R07 native completion.

## Regression fix
CI 48815057100 failed dynamic call coverage: new set_parameters path was not exercised by the tracing suite, even though 102 preceding fixtures passed. Add the actual production repair orchestration to the dynamic test suite with both general and hair_bones API arguments, real file hash/receipt verification, retained two-step correction and all-state rollback. Native and browser responses are fixtures; this fixes the missing executable call-path coverage, not proof of a real native repair.

## Native hair ownership evidence
A complete per-native-hair-group reversible stiffness probe is integrated after accepted physics correction, including models that need no correction. Every declared native group is probed in isolation; record actual changed runtime joints, re-export after restoration, verify unchanged baseline settings, detect overlaps, and join observed indices to actual exported mesh weight/ancestry evidence and chain indices. This is stronger than matching names, but still not a full native geometry ownership proof. Clothing/accessory aggregate controls cannot prove exclusive per-item ownership. Native export execution is still unavailable here. The mapping adds two trial exports per hair group and may be expensive; no performance claim until measured. Previous dynamic regression 48815425434 passed on both OS.
