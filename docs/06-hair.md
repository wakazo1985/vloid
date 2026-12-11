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
CI: https://github.com/wakazo1985/vloid/actions/runs/48757718569 。初回確認時点では結果未確定。追加のHairSetレシート修正はコミット 4661f44778a1931abdd9a10e73f67c88ac4ce551。
公開元の実装根拠: https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/tools_hair.py
および runtime_hair.py, runtime_edit.py, tests/hair_authoring_acceptance.py, agent/parameters.js, agent/hair_groups.js。

## 制約・残件
単一画像の奥行きや隠れた髪の正確な復元は保証しない。現段階は既存プリセット＋ブラシ毛束の調整と追加で、プロシージャル髪の長さ・本数、完全新規ガイド、個別毛束材質の視覚一致、髪なしの処理は未実装。物理挙動の品質、保存再読込、実機の形状一致は12/14、画像との自動誤差修正は10。Qwen実推論とネイティブVRoid実行は未確認。工程06は部分実装であり完全完了扱いにしない。