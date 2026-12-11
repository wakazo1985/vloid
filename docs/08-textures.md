# 工程08 — UVテクスチャの自動生成（第一段階）

## 実装
- texture_fit.py: 固定版VRoid Character MCPの list_texture_regions、open_texture_editor、inspect_texture_canvas、list_texture_layers、export_texture_layer、export_texture_guide、recolor_texture_layer、replace_texture_layer、close_texture_editor を利用。
- 工程04の解析済みPNG・PSDレイヤーとネイティブのUVガイド・既存ラスターを比較し、Qwen3-VLに対象IDと編集内容を提案させる。
- 対応UV領域で既存ラスターを色変更。衣装の部分模様はPillowのリサイズ・合成により転写し、既存の不透明領域内に制限。元のアルファと対象外の画素を保持。AIによる矩形対応であり、三次元投影の精度やUVアイランドの一致は実証していない。
- 読み戻し可能な正確なレイヤーID・画像ID・現在PNGハッシュ・状態ハッシュを使用。上流がRGBA8読み戻しと非画素状態を検査する。アプリ側で再度PNGを取得し、アルファ、転写結果、スタック情報を比較。
- 元レイヤーPNG、UVガイド、比較シート、生成PNG、読み戻しPNG、操作報告をジョブに保存。ネイティブのsavesには一時PNGのみ配置して処理後に除去。
- 05〜07と同一MCPセッションで実行し、後段のAI編集を制限。
- 上流仕様: https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/texture_tools.py
- 同 runtime_textures.py、texture_input.py、texture_layer_state.py、agent/textures.js。
- Pillow既存ライブラリを使用。新しい画像認識エンジンは実装しない。

## 検証
tests/test_texture_fit.py: 画素・アルファ保持、座標不正拒否、透明な転写先拒否、空の転写元拒否、模擬MCPでの転写・ハッシュ・読み戻しの5件。CI run 48761880723。
工程07の最終回帰CI run 48760664810 は全体成功。
Qwen3-VLの実推論試験 run 48756130957 は確認時点でモデル準備中。

## 残件
この実装は第一段階。任意の衣装のUV全面生成、眼・顔・身体の局所化粧と模様、髪材質のUVレイヤー、爪等、透過形状の作成、新規レイヤーの追加、正確なUVアイランド投影を網羅していない。現段階では既存レイヤーの色変更と小領域の衣装模様転写。UVガイドが取得できない対象は完了扱いしない。実機での見た目、保存再読込、AI推論精度は未検証。工程08は未完了。

## 第二段階の追加実装
- texture_detail.py: export_texture_surface の実際の image/UV/triangles を用いて Pillow のポリゴン描画で編集画像ごとのUVカバレッジを生成。UnityのV上向きをPNGの上原点に変換し、対応矩形が範囲外に出る場合は拒否。独立したUVアイランドの投影・カメラ較正は未実装。
- 顔の局所化粧・BodySkinの模様は export_makeup_region_mask / export_body_paint_mask、preview_*_marks / paint_*_marks を利用し、新規ネイティブレイヤーを作成。新規レイヤーと既存の状態・順序・実PNG画素を照合。
- 衣装の新規レイヤーは単一の正確な編集画像を確認できる場合のみ import_texture_layer で追加。複数の画像への割り当ては未実装。
- 髪は begin_hair_edit と recolor_texture_layer で既存材質ラスターの色を変更し、アルファと読み戻しを検査。新規髪模様の全面生成ではない。
- 足爪は inspect_toenail_targets と preview_toenail_color / paint_toenail_color を使用し、分離可能なネイティブ対象だけを編集。手爪はレンダラーと編集キャンバスの対応が未確定のため未実装。
- tests/test_texture_detail.py に5件追加（UV向き・範囲・不正三角形・描画引数・模擬MCP新規レイヤー）。追試 run 48762725309。
- Qwen実推論 run 48756130957 はモデル準備ステップで cancelled、推論ステップ skipped。接続成功の証拠なし。原因はログ未確認。05以降の実画像によるAI生成の検証は未完了。
- 工程08は未完了。全面UV生成、単一画像の見えない部分の推定、正確な投影対応、手爪、髪模様、個別実機品質は残る。
