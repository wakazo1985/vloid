# 工程06 — 髪型の自動立体生成

## 実装
- 固定版 VRoid Character MCP の公開ヘアAPIを利用する hair_fit.py を追加。独自メッシュエンジンなし。
- 全ページの owned HairSet プリセットを取得し、Qwen3-VLで最大6候補を抽出、ネイティブ preview_presets のPNGと参照画像を比較して選定する。
- 複合HairSetの選択チェックが外れる仕様は upstream runtime_edit.py の変更確認レシートで区別する。外れた場合はプリセット完全一致とは判定しない。
- list_hair_groups / list_hair_nodes / list_hair_strand_points によりブラシグループ・局所ガイド座標を取得。AI提案のスケール係数（0.5〜2）・追加毛束の制御点（2〜64点、既存根元から1cm以内）・幅厚（0.01〜0.1）を検証してから上流APIを呼ぶ。同一計画内でブラシ拡縮と描画を併用しない。追加毛束は上流の自動法線と読み戻しを利用。
- colors/Hair/All の実データを取得し、色を変更・再照合。アルファは維持。形状変更カテゴリのみボーン生成と一覧確認。
- 工程05の同じMCPセッションに接続し、後段AIによる髪プリセットと髪型の再変更を制限。
- 設定・前後グループ・アンカー座標・操作レシート・プリセット比較画像をジョブ内に保存。

## 検証
tests/test_hair_fit.py に不明プリセット拒否、スケール範囲、アンカー距離・点の妥当性、正常描画計画、模擬MCP全フローを追加。
CI: https://github.com/wakazo1985/vloid/actions/runs/48757718569 。初回の5件は全件合格、CI全体も成功。追加のHairSetレシート修正はコミット 4661f44778a1931abdd9a10e73f67c88ac4ce551。
公開元の実装根拠: https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/tools_hair.py
および runtime_hair.py, runtime_edit.py, tests/hair_authoring_acceptance.py, agent/parameters.js, agent/hair_groups.js。

## 制約・残件
単一画像の奥行きや隠れた髪の正確な復元は保証しない。現段階は既存プリセットと既存ガイド座標系を参照する立体編集。任意の新規座標系の自動推定、髪なしの処理、個別毛束材質の視覚一致は未確認または未実装。物理挙動の品質、保存再読込、実機の形状一致は12/14、画像との自動誤差修正は10。Qwen実推論とネイティブVRoid実行は未確認。工程06は下記追記の通り拡張済み。
## 工程06追記 — プロシージャル・ガイド・材質
- hair_detail.py を追加し、同一セッション内で set_procedural_hair、clone_brush_hair、edit_hair_structure(add_brush)、draw_hair_strand、set_hair_material、set_hair_material_color を利用する。プロシージャルの正確な上下限は上流が実UIの値から検証する。
- 既存ガイドの位置/回転/拡縮を取得し、新規ガイドを作成して同じ座標系に設定・読み戻し。新規毛束の点列を照合。新規の任意ガイド配置を推定したことにはならない。
- 共有材質のIDと読み戻し可能な色チャンネルを再取得して編集。読み戻し不能なグローバルbase overlayを除外し、色変更の適用を確認する。共有材質の可視的な一致は未確認。
- 拡張前のテスト5件は run 48757718569 / job 149889357170 のログで確認済み。
- 拡張後の5件追加（計10件）のテストステップは run 48758446994 / job 149891843598 で成功。確認時点でジョブ全体は実行中であり、ログダウンロードは404のため個別出力未取得。成功したステップの状態でのみ判定する。
- 05のQwen3-VL実推論は run 48756130957 で確認時点モデル準備中。ネイティブ実機の形状・保存・物理・品質は未確認。05/06のAI接続と14の総合検証に残す。
