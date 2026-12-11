# 工程07 — 衣装・アクセサリーの自動生成

## 実装
- outfit_fit.py: 固定版の公開MCP APIで所有済み衣装プリセットを全ページ取得し、参照画像と工程04の領域情報を使いQwen3-VLが候補を提案する。実ID、カテゴリ、重複、複合セットの適用順を検証。
- list_texture_regions / open_texture_editor / list_clothing_templates / add_clothing_template / close_texture_editor を利用。内側から外側へ追加し、上流の既存レイヤー保持・追加ID・画像・settledを確認。
- 衣装とアクセサリーの型付き制御を一覧化し、範囲、整数、選択肢、色の重複バインドを検査。書き込み後に読み戻しを比較する。
- list_accessory_templates の重複IDは上流が一意に識別できないため対象外。edit_accessories の追加・削除は実インスタンス一覧の差分で確認。
- auto_generate.py の同じMCPセッションに接続。後段AIをレビューと保存・出力に限定し、05〜07の編集を無断で上書きしない。
- 各操作を stage07-outfit.json に保存する。
- 参照: https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/tools_accessories.py
- 同固定版 tools_parameters.py, texture_tools.py, agent/parameters.js, agent/textures.js。

## 検証
tests/test_outfit_fit.py の5件（不明ID、重複ID、範囲、列挙値、模擬MCP全フロー）をCIに登録。確認時点で未確定。ネイティブ実機の生成成功とは区別する。

## 残件
靴の専用テンプレート、アクセサリーの位置/回転・任意形状、全衣装の色・UV模様、追加の実物形状と着用組み合わせの照合は未実装または未確認。色・UVは08、画像との比較・修正は10、実機総合検証は14。XWear/XRoidの別形式に自動変換しない。工程07は部分実装で未完了。
