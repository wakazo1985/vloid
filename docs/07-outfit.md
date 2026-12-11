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
tests/test_outfit_fit.py の5件（不明ID、重複ID、範囲、列挙値、模擬MCP全フロー）をCIに登録。初回5件のCIテストステップは合格（48760091215）。ネイティブ実機の生成成功とは区別する。

## 残件
衣装・アクセサリーの任意形状、全衣装の色・UV模様、着用組み合わせの見た目は未実装または未確認。色・UVは08、画像との比較・修正は10、実機総合検証は14。XWear/XRoidの別形式に自動変換しない。工程07の追加実装は下記。

## 追加実装と検証
- list_shoe_templates / add_shoe_template を接続。参照に靴が見える場合の専用テンプレート選択、必要に応じた既存靴の置換を実装。list_groups の完全な所属確認と removable=true を前提に、完全型名 TransferableGroupType.N00.Level1.Shoes のみを remove_items で処理。他のグループIDを保持し、追加された靴IDを再取得して照合する。
- アクセサリーの PartOriginLocalPosition / Rotation / Scale を公開元 agent/parameters.js に沿って追加。現在のローカル値を基準に、位置3cm以内、回転45度以内（単位クォータニオン）、拡縮0.5〜2倍の保守的なアプリ側制約を設定。これは上流の全可動範囲ではない。読み戻しを比較する。
- 追加3件を含む計8件のテストステップは CI run 48760535895 / job 149898983617 で合格。確認時点で全体CIは未確定。
- 続くコミット f01226fde07bc6ead040de2bc5f065e5aaab65ae で、衣装の選択順による競合を検出する再一覧を追加。この変更の追試は未確定。
- Qwen実推論およびネイティブVRoid上の生成品質は未確認。実行できる任意の衣装・小物の新規メッシュ作成を保証しない。UV/テクスチャは08、総合実機は14。
