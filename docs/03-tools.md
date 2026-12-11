# 工程03 — 全158操作の対応表

固定元: [公開ツールリファレンス](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md) / [入力契約基準](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/expected-tools.json)

入力名と必須フラグを全件突合。158/158、一意。スキーマ指紋 `sha256:def1f1d25d98948212757a5ef89afbbfacb5e1a4df484797aa9d1cfce550d1b8`。
現行 auto_generate.py 公開: 23件、未公開: 135件。vroid_export.py バッチ参照: 5件（重複あり）。公開済みは実動作合格を意味しない。

各ツールの型・既定値・前提・採用候補は [機械可読対応表](03-tool-catalog.json) に記録。出力欄は機能概要であり厳密な出力JSON schemaではない。上流に統一出力schemaが公開されていないため、厳密な出力構造は個別ソース・接続検査で確認する。原文の個別条件はリンクを参照する。以下は採用計画であり、本番allowlist変更ではない。

## セッション・状態（12件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[restart_session](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#restart_session)|専用コピー再起動・新モデルID|なし|アプリ制御専用・AI直接不可|なし|
|[get_status](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_status)|状態・モデルID・ツール指紋|なし|アプリ制御専用|あり|
|[attach_open_vroid](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#attach_open_vroid)|利用者の開いたウィンドウに接続|なし|自動生成除外|なし|
|[detach_open_vroid](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#detach_open_vroid)|既存ウィンドウから切断|なし|自動生成除外|なし|
|[get_attached_state](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_attached_state)|中断状態と復旧トークン|なし|自動生成除外|なし|
|[acknowledge_attached_state](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#acknowledge_attached_state)|復旧確認・編集再開|recovery_token|自動生成除外|なし|
|[return_to_main_menu](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#return_to_main_menu)|メニュー遷移・メニューID|expected_model|アプリ制御専用・AI直接不可|なし|
|[create_from_menu](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#create_from_menu)|テンプレート新規モデル|expected_menu|アプリ制御専用|あり|
|[open_from_menu](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#open_from_menu)|保存済みモデル読込|expected_menu, filename|アプリ制御専用・AI直接不可|なし|
|[exit_vroid](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#exit_vroid)|対象セッション終了|expected_model|アプリ制御専用・AI直接不可|なし|
|[get_help](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_help)|登録スキーマ・操作説明|なし|アプリ制御専用|なし|
|[run_batch](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#run_batch)|順次実行結果・部分失敗|operations|アプリ制御専用・AI直接不可|なし|

## 基本編集・保存（33件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[list_parameters](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_parameters)|型付きパラメーター一覧・範囲・単位|domain|実装候補|あり|
|[set_parameters](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_parameters)|型付き設定結果・適用済み項目|expected_model, domain, changes|実装候補|あり|
|[list_presets](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_presets)|プリセットID一覧・ページ情報|area|実装候補|あり|
|[preview_presets](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_presets)|プリセット画像・マニフェスト|expected_model, area, preset_ids|実装候補|あり|
|[apply_preset](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#apply_preset)|プリセット適用結果|expected_model, area, preset_id|実装候補|あり|
|[list_face_params](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_face_params)|顔スライダーID・値・範囲|なし|実装候補|あり|
|[set_face_params](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_face_params)|顔編集結果|expected_model, changes|実装候補|あり|
|[list_body_params](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_body_params)|体型スライダーID・値・範囲|なし|実装候補|あり|
|[set_body_params](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_body_params)|体型編集結果|expected_model, changes|実装候補|あり|
|[list_clothing_params](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_clothing_params)|着用衣装スライダー一覧|なし|実装候補|あり|
|[set_clothing_params](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_clothing_params)|衣装編集結果|expected_model, changes|実装候補|あり|
|[list_hair_presets](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_hair_presets)|髪プリセット一覧|なし|実装候補|あり|
|[apply_hair_preset](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#apply_hair_preset)|髪プリセット適用|expected_model, preset_id|実装候補|あり|
|[list_clothing_presets](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_clothing_presets)|衣装プリセット一覧|なし|実装候補|あり|
|[apply_clothing_preset](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#apply_clothing_preset)|衣装プリセット適用|expected_model, preset_id|実装候補|あり|
|[list_shoe_templates](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_shoe_templates)|靴テンプレート一覧|expected_model|実装候補|なし|
|[add_shoe_template](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#add_shoe_template)|靴の追加結果|expected_model, template_id|実装候補|なし|
|[get_height](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_height)|現在の身長|なし|実装候補|なし|
|[set_height](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_height)|身長調整結果|expected_model, centimeters|実装候補|なし|
|[undo](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#undo)|履歴の取り消し|expected_model|アプリ制御専用・AI直接不可|なし|
|[redo](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#redo)|履歴の再適用|expected_model|アプリ制御専用・AI直接不可|なし|
|[save_as](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#save_as)|新規VROIDスナップショット|expected_model, filename|アプリ制御専用|あり|
|[open_character](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#open_character)|保存モデルの読込|expected_model, filename|アプリ制御専用・AI直接不可|なし|
|[save_character](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#save_character)|関連付け済みファイルへの保存|expected_model|自動生成除外|なし|
|[save_character_as](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#save_character_as)|新規パスへの保存・関連付け|expected_model, path|自動生成除外|なし|
|[new_character](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#new_character)|テンプレートから新規作成|expected_model|アプリ制御専用・AI直接不可|あり|
|[list_parts](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_parts)|交換可能な部位一覧|expected_model|実装候補|あり|
|[replace_part](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#replace_part)|部位交換結果|expected_model, part_id|実装候補|なし|
|[save_custom_items](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#save_custom_items)|部位別カスタムアイテム保存|expected_model|アプリ制御専用|なし|
|[export_vrm](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_vrm)|VRMファイル生成結果|expected_model, filename|アプリ制御専用|あり|
|[get_vrm_export_options](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_vrm_export_options)|現在の出力設定・選択肢|expected_model|アプリ制御専用|なし|
|[set_body_size](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_body_size)|身体サイズ調整結果|expected_model, height_cm|実装候補|なし|
|[vroid_measure](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#vroid_measure)|モデル計測値|expected_model|実装候補|なし|

## 部位・グループ・登録素材（9件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[list_groups](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_groups)|グループID・所有情報|expected_model|実装候補|なし|
|[list_group_parameters](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_group_parameters)|グループの型付き制御一覧|expected_model, group_id|実装候補|なし|
|[set_group_parameters](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_group_parameters)|グループ編集結果|expected_model, group_id, changes|実装候補|なし|
|[list_sections](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_sections)|現在の部位区分|expected_model|実装候補|なし|
|[list_categories](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_categories)|カテゴリID・グループ一覧|expected_model|実装候補|なし|
|[enter_category](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#enter_category)|カテゴリに対応するグループ解決|expected_model, section, category|実装候補|なし|
|[remove_items](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#remove_items)|指定部位の除去|expected_model, group|アプリ制御専用・AI直接不可|なし|
|[apply_custom_item](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#apply_custom_item)|カスタムアイテム適用|expected_model, filename|実装候補|なし|
|[apply_custom_item_by_key](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#apply_custom_item_by_key)|登録キーでアイテム適用|expected_model, key|実装候補|なし|

## プリセットカタログ・比較画角（8件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[sync_preset_cache](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#sync_preset_cache)|プリセットキャッシュ同期|expected_model|実装候補|なし|
|[search_preset_cache](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#search_preset_cache)|キャッシュ検索結果|なし|実装候補|なし|
|[annotate_preset_cache](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#annotate_preset_cache)|ラベル・タグ・色情報の登録|key, author|実装候補|なし|
|[build_preset_thumbnails](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#build_preset_thumbnails)|比較用サムネイル生成|expected_model, category|実装候補|なし|
|[preset_thumbnail](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preset_thumbnail)|保存済みサムネイル取得|key|実装候補|なし|
|[get_preset_framing](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_preset_framing)|部位ごとの画角設定|なし|実装候補|なし|
|[set_preset_framing](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_preset_framing)|画角設定の保存|category|実装候補|なし|
|[reset_preset_framing](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#reset_preset_framing)|画角設定の初期化|なし|実装候補|なし|

## 髪型・毛束・髪ボーン（19件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[list_hair_nodes](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_hair_nodes)|髪ノードID一覧|なし|実装候補|なし|
|[list_hair_bone_groups](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_hair_bone_groups)|髪ボーングループ一覧|なし|実装候補|なし|
|[generate_hair_bones](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#generate_hair_bones)|髪の揺れ用ボーン生成|expected_model|実装候補|なし|
|[edit_hair_structure](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#edit_hair_structure)|髪グループ構造編集|expected_model, category, action|実装候補|なし|
|[draw_hair_strand](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#draw_hair_strand)|毛束の点列から作成|expected_model, category, group_id, points|実装候補|なし|
|[list_hair_strand_points](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_hair_strand_points)|毛束制御点一覧|expected_model, category, node_id|実装候補|なし|
|[move_hair_strand_point](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#move_hair_strand_point)|毛束制御点編集|expected_model, category, node_id, index, point|実装候補|なし|
|[duplicate_hair_strand](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#duplicate_hair_strand)|毛束複製|expected_model, category, node_id|実装候補|なし|
|[list_hair_color_elements](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_hair_color_elements)|毛束色要素一覧|expected_model, category, node_id|実装候補|なし|
|[set_hair_color](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_hair_color)|色要素設定・描画反映制約あり|expected_model, category, node_id, changes, address|実装候補|なし|
|[list_hair_materials](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_hair_materials)|共有髪材質一覧|expected_model|実装候補|なし|
|[set_hair_material](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_hair_material)|毛束の共有材質変更|expected_model, category, node_id, shared_material_id|実装候補|なし|
|[list_hair_groups](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_hair_groups)|髪グループ一覧|expected_model|実装候補|なし|
|[set_procedural_hair](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_procedural_hair)|生成髪の長さ・本数調整|expected_model, category, scope|実装候補|なし|
|[scale_brush_hair](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#scale_brush_hair)|ブラシ毛束拡縮|expected_model, category, scope, factor|実装候補|なし|
|[clone_brush_hair](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#clone_brush_hair)|ブラシ毛束複製|expected_model, category, scope, offset|実装候補|なし|
|[inspect_hair_materials](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_hair_materials)|髪材質の詳細|expected_model|実装候補|なし|
|[set_hair_material_color](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_hair_material_color)|髪材質の色設定|expected_model, material_id, key, color|実装候補|なし|
|[begin_hair_edit](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#begin_hair_edit)|髪材質の編集開始|expected_model, material_id|実装候補|なし|

## アクセサリー・表情・カメラ（9件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[list_accessory_templates](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_accessory_templates)|アクセサリーテンプレート一覧|なし|実装候補|なし|
|[list_accessories](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_accessories)|装着アクセサリー一覧|なし|実装候補|なし|
|[edit_accessories](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#edit_accessories)|アクセサリー編集結果|expected_model, action|実装候補|なし|
|[list_expressions](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_expressions)|表情ID一覧|なし|実装候補|なし|
|[set_preview_mode](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_preview_mode)|プレビュー状態切替|expected_model, mode|実装候補|なし|
|[set_photo_camera](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_photo_camera)|撮影カメラ設定|expected_model, position, target|実装候補|なし|
|[preview_expression](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_expression)|表情プレビュー|expected_model|実装候補|なし|
|[face_preview](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#face_preview)|顔の表情・フィルター確認|expected_model|実装候補|なし|
|[editor_camera](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#editor_camera)|編集カメラ状態・操作結果|expected_model|実装候補|なし|

## 撮影・レビュー（4件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[screenshot](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#screenshot)|指定視点の画像|expected_model|実装候補|あり|
|[screenshot_metadata](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#screenshot_metadata)|画像・有効画角・画質情報|expected_model|実装候補|なし|
|[capture_review](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#capture_review)|複数視点画像とレビュー記録|expected_model|アプリ制御専用|あり|
|[capture_body_reference](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#capture_body_reference)|身体参照データ|expected_model|実装候補|なし|

## UV・テクスチャ・メイク（40件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[inspect_texture_renderers](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_texture_renderers)|描画材質情報|expected_model|実装候補|なし|
|[list_texture_regions](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_texture_regions)|テクスチャ領域ID一覧|expected_model|実装候補|なし|
|[list_texture_layers](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_texture_layers)|レイヤーID・状態一覧|expected_model, region_id|実装候補|なし|
|[list_clothing_templates](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_clothing_templates)|衣装テンプレート一覧|expected_model, region_id|実装候補|なし|
|[add_clothing_template](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#add_clothing_template)|衣装テンプレート追加|expected_model, region_id, template_id|実装候補|なし|
|[open_texture_editor](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#open_texture_editor)|テクスチャ編集画面開始|expected_model, region_id|実装候補|なし|
|[inspect_texture_canvas](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_texture_canvas)|キャンバス状態・ID|expected_model|実装候補|なし|
|[close_texture_editor](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#close_texture_editor)|テクスチャ編集終了|expected_model|実装候補|なし|
|[export_texture_layer](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_texture_layer)|レイヤー画像出力|expected_model, region_id, layer_id|実装候補|なし|
|[export_texture_guide](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_texture_guide)|UVガイド画像出力|expected_model|実装候補|なし|
|[export_texture_surface](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_texture_surface)|キャンバス表面画像出力|expected_model|実装候補|なし|
|[import_texture_layer](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#import_texture_layer)|PNGレイヤー追加|expected_model, region_id, image_id, filename, layer_name, expected_png_sha256|実装候補|なし|
|[set_texture_layer_state](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_texture_layer_state)|表示・透明度変更|expected_model, region_id, layer_id, expected_state_sha256|実装候補|なし|
|[rename_texture_layer](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#rename_texture_layer)|レイヤー名変更|expected_model, region_id, layer_id, expected_state_sha256, name|実装候補|なし|
|[delete_texture_layer](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#delete_texture_layer)|レイヤー削除|expected_model, region_id, layer_id, expected_state_sha256, expected_stack_sha256|アプリ制御専用・AI直接不可|なし|
|[reorder_texture_layers](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#reorder_texture_layers)|レイヤー順序変更|expected_model, region_id, image_id, expected_stack_sha256, layer_ids|実装候補|なし|
|[set_texture_layer_blend](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_texture_layer_blend)|合成モード変更|expected_model, region_id, layer_id, expected_state_sha256, composition_mode|実装候補|なし|
|[export_renderer_texture](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_renderer_texture)|描画材質画像出力|expected_model, mesh_name|実装候補|なし|
|[pick_texture_uv](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#pick_texture_uv)|指定レイのUV情報|expected_model, mesh_name, ray_origin, ray_direction|実装候補|なし|
|[export_nail_uv_map](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_nail_uv_map)|爪UVマップ出力|expected_model|実装候補|なし|
|[capture_texture_detail](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#capture_texture_detail)|局所画像取得|expected_model, target, direction|実装候補|なし|
|[export_makeup_region_mask](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_makeup_region_mask)|メイク領域マスク|expected_model, region_id, layer_id|実装候補|なし|
|[preview_makeup_marks](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_makeup_marks)|メイク描画プレビュー|expected_model, mask_id, expected_mask_sha256, marks|実装候補|なし|
|[paint_makeup_marks](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#paint_makeup_marks)|メイクレイヤー生成|expected_model, mask_id, expected_mask_sha256, marks|実装候補|なし|
|[recolor_texture_layer](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#recolor_texture_layer)|既存レイヤー色変更|expected_model, region_id, image_id, layer_id, color, expected_layer_sha256|実装候補|なし|
|[replace_texture_layer](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#replace_texture_layer)|レイヤーPNG差し替え|expected_model, region_id, image_id, layer_id, filename, expected_png_sha256, expected_layer_sha256|実装候補|なし|
|[colorize](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#colorize)|部位・材質・レイヤー着色|expected_model, target, color, group_id|実装候補|なし|
|[begin_clothing_edit](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#begin_clothing_edit)|衣装編集開始|expected_model, group_id|実装候補|なし|
|[export_body_paint_mask](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_body_paint_mask)|身体描画マスク|expected_model, region_id|実装候補|なし|
|[preview_body_marks](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_body_marks)|身体模様プレビュー|expected_model, mask_id, expected_mask_sha256, marks|実装候補|なし|
|[paint_body_marks](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#paint_body_marks)|身体模様描画|expected_model, mask_id, expected_mask_sha256, marks|実装候補|なし|
|[preview_body_decal](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_body_decal)|デカールプレビュー|expected_model, mask_id, filename, png_sha256, expected_mask_sha256|実装候補|なし|
|[paint_body_decal](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#paint_body_decal)|デカール描画|expected_model, mask_id, filename, png_sha256, expected_mask_sha256|実装候補|なし|
|[preview_freckles](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_freckles)|そばかすプレビュー|expected_model, mask_id, color, expected_mask_sha256|実装候補|なし|
|[paint_freckles](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#paint_freckles)|そばかす描画|expected_model, mask_id, color, expected_mask_sha256|実装候補|なし|
|[preview_moles](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_moles)|ほくろプレビュー|expected_model, mask_id, expected_mask_sha256, moles|実装候補|なし|
|[paint_moles](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#paint_moles)|ほくろ描画|expected_model, mask_id, expected_mask_sha256, moles|実装候補|なし|
|[inspect_toenail_targets](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_toenail_targets)|足爪対象一覧|expected_model|実装候補|なし|
|[preview_toenail_color](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#preview_toenail_color)|足爪着色プレビュー|expected_model, region_id, map_id, expected_map_sha256, nails|実装候補|なし|
|[paint_toenail_color](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#paint_toenail_color)|足爪着色|expected_model, region_id, map_id, expected_map_sha256, nails|実装候補|なし|

## 外部衣装着せ替え・XRoid（22件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[get_wear_status](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_wear_status)|着せ替え状態・専用ID|なし|別出力経路・保留|なし|
|[open_wear_project](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#open_wear_project)|XRoid読込|filename, expected_wear|別出力経路・保留|なし|
|[open_current_in_wear](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#open_current_in_wear)|現在のモデルを着せ替えへ|expected_model, expected_wear, filename|別出力経路・保留|なし|
|[import_xwear](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#import_xwear)|XWear衣装読込|filename, expected_wear|別出力経路・保留|なし|
|[get_wear_snapshot](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#get_wear_snapshot)|着せ替え状態一覧|expected_wear|別出力経路・保留|なし|
|[set_wear_fit](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_wear_fit)|衣装フィット調整|expected_wear, item_id, fit_y, fit_z|別出力経路・保留|なし|
|[inspect_wear_body_occlusion](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_wear_body_occlusion)|身体隠蔽状態とトークン|expected_wear|別出力経路・保留|なし|
|[set_wear_body_occlusion](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_wear_body_occlusion)|身体隠蔽頂点設定|expected_wear, expected_occlusion_token, hidden_vertices|別出力経路・保留|なし|
|[inspect_wear_native_shoes](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_wear_native_shoes)|元の靴の表示状態|expected_wear|別出力経路・保留|なし|
|[set_wear_native_shoes_visible](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_wear_native_shoes_visible)|元の靴の表示変更|expected_wear, expected_visibility_token, visible|別出力経路・保留|なし|
|[inspect_wear_fit_context](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_wear_fit_context)|衣装フィット参照情報|expected_wear, item_id, mesh_names|別出力経路・保留|なし|
|[capture_wear_reference](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#capture_wear_reference)|着せ替え参照データ|expected_wear, item_id|別出力経路・保留|なし|
|[capture_wear_review](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#capture_wear_review)|着せ替えの視点別画像|expected_wear|別出力経路・保留|なし|
|[capture_wear_motion](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#capture_wear_motion)|動作中の画像列|expected_wear|別出力経路・保留|なし|
|[list_wear_preview_clips](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#list_wear_preview_clips)|動作クリップ一覧|expected_wear|別出力経路・保留|なし|
|[select_wear_preview_clip](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#select_wear_preview_clip)|動作クリップ選択|expected_wear|別出力経路・保留|なし|
|[hold_wear_preview_pose](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#hold_wear_preview_pose)|指定時刻の姿勢固定|expected_wear, clip_id, seconds|別出力経路・保留|なし|
|[sample_wear_preview_rig](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#sample_wear_preview_rig)|姿勢時のリグ情報|expected_wear|別出力経路・保留|なし|
|[pose_wear_preview_legs](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#pose_wear_preview_legs)|確認用脚姿勢変更|expected_wear, clip_id, seconds|別出力経路・保留|なし|
|[set_wear_animation](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#set_wear_animation)|再生状態切替|expected_wear, playing|別出力経路・保留|なし|
|[save_wear_project](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#save_wear_project)|XRoidファイル保存|filename, expected_wear|別出力経路・保留|なし|
|[export_wear_vrm](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#export_wear_vrm)|着せ替えVRM出力|filename, expected_wear, title, author|別出力経路・保留|なし|

## 内部API調査（2件）
|操作（公開元）|機能・出力概要|必須引数|自動生成方針|現行AI公開|
|---|---|---|---|---|
|[inspect_native_api](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#inspect_native_api)|内部API型・メンバー調査|class_name|アプリ制御専用・AI直接不可|なし|
|[search_native_classes](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/tools/TOOLS.md#search_native_classes)|内部クラス検索結果|substring|アプリ制御専用・AI直接不可|なし|

## 実装時に守る条件
- 最新のget_statusと一覧からID・モデルtoken・範囲を取得。プリセット変更後は再取得。見た目の推定値をネイティブIDや実測身長として使わない。
- 書き込みは上流の入力schema・型・範囲、ファイルのハッシュ、対象の所有を照合。部分適用・不確実状態は停止し確認。未知の値を推測しない。
- 専用コピーのみ。利用者の通常起動中VRoidへのattach、関連付け済みモデルの上書き、任意のバッチ経由のallowlist迂回を許可しない。
- 現行AI公開にあるnew_characterのdiscard_unsaved強制と、save_as/export_vrmのAIによる任意呼び出しは後工程で管理側の明示的な状態機械へ移す。現時点では未修正。
- 髪の個別色は上流の可視反映制約あり。UVガイド・レイヤーID・ハッシュは上流の実データで確認する。既存レイヤーを盲目的に上書きしない。
- XWear/XRoidの22件は普通のVROID保存と別経路。VROID再編集を主目的とし、自動的にXRoidへ置き換えない。
- mcjo79移植の公式対応表 [MIGRATION.md](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/MIGRATION.md) は固定版の53元操作と移植先を記載。brainromは [LICENSING.md](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/LICENSING.md) がプリセット名・アルゴリズム等の移植を記載。別エンジンの重複導入はしない。移植済み機能を優先し、網羅性や実機成功を推測しない。
- [SCOPE.md](https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/SCOPE.md) の145件は歴史的説明。現在の158件は固定版の生成済み一覧とスキーマ指紋で確定。上流開発版であり安定版ではない。

## 判定
158件の入力契約・用途・現行利用・採用方針の棚卸し完了。実際のネイティブスライダー値・プリセット・モデル固有のIDは静的一覧では確定できない。05〜12で公開元の一覧呼び出しを通じて確認する。画像生成品質・実機総合検証は14。03でアプリの生成ロジックは変更しない。
