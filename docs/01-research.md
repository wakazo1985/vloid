# 工程01 — 公開技術調査・採用判定
調査日: 2026-12-11
対象: 写真・イラストから編集可能な VROID と配信用 VRM をローカル生成する Windows GUI アプリ。
制約: 同一フォルダ管理、既存公開技術を優先、独自推論・独自ファイル形式生成を避ける。実機検証は工程02以降。
この文書は公開README・公式仕様・研究プロジェクトの調査記録であり、ソース全行監査・実機合格記録ではない。

## A. 出力方式の判定
公式ファイル形式: https://vroid.pixiv.help/hc/en-us/articles/23731198070809-About-file-formats-used-by-VRoid-Studio
カスタムアイテム: https://vroid.pixiv.help/hc/en-us/articles/900005583186-How-to-Use-Custom-Items
VRMをVRoid Studioで開いて再編集できないため、ネイティブ編集を主経路に固定する。任意メッシュ生成は参照形状または別途VRM出力にしか使わない。VROIDとVRMを混同しない。

## B. 当初の9候補の調査
|名称・資料|機能・制約|採用判定と工程|
|---|---|---|
|[VRoid Character MCP](https://github.com/froz3ncore/VRoid-Character-MCP/blob/main/README.md)、[操作一覧](https://github.com/froz3ncore/VRoid-Character-MCP/blob/main/tools/TOOLS.md)|0.5.0.dev0、158ツールと記載。Windows、指定ハッシュの2.14.0または署名済み2.16.0。Frida、Python、Node。専用コピーで編集・髪・テクスチャ・衣装・表情・保存。移植操作の実機検証は未完、毛束別色は描画に反映されない既知制約。|主経路。02起動・doctor・ツール列挙、03スキーマ、05-12編集・保存・QA。開発ブランチの取得コミットを固定する必要。|
|[VRoid Studio MCP](https://github.com/brainrom/vroid-studio-mcp/blob/master/README.md)|2.14.0、BepInEx IL2CPP、localhost:17891、プリセット・パラメータ・色・プレビュー。内部/外部API資料あり。|03でAPIと主経路の対応を比較。重複部分は移植済み実装を再利用。主経路不適合時の代替。|
|[VRoid MCP Bridge](https://github.com/mcjo79/vroid-mcp/blob/main/README.md)|v0.15、59ツール、髪制御点・髪ボーン・衣装スライダー、VRM出力。標準インストーラはLocalAppDataや外部AIクライアント設定を変更。|03で操作・移植カバレッジ比較。標準インストーラはフォルダ完結に反するので採用しない。必要なら専用コピーで直接利用。|
|[See-through](https://github.com/shitagaki-lab/see-through)|SIGGRAPH 2026、公式 inference/scripts/inference_psd.py、LayerDiff、深度推定、パーツ分割。結果は2.5D/PSD、編集可能3Dではない。|04画像分割、06/07/08参照素材。02でWindows CUDA・実PSD出力、VRAMを測る。|
|[Anime Face Detector](https://github.com/hysts/anime-face-detector/blob/main/README.md)|0.1.0、Python3.12+、PyTorch、YOLOv3/Faster R-CNNと28点HRNet。正面寄りのイラスト顔。|04/05、2検出器比較。斜め・極端なデフォルメは別途評価。|
|[MediaPipe Face](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker)、[Pose](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)|顔478点、身体33点、任意で表情52係数・姿勢マスク。推定値であり身体実測やVRoidスライダーとは別。|04/05/10、写真の顔・体型・参照比較。イラスト検出精度は別枠で測る。|
|[CustomItemForge](https://github.com/P3M-ACTF/CustomItemForge/blob/main/README.md)|0.1.1-alpha.0、Python3.12+、inspect/validate/compare/probe、髪の校正は2.14.0。衣装・アクセサリー統合はサンプル不足。|02でCLI、11でカスタムアイテム検査。任意の.vroid生成器としては使わない。|
|[Charakuru](https://github.com/nanocle/Charakuru)、[導入手順](https://github.com/nanocle/Charakuru/blob/main/docs/getting-started.md)|全身画像→複数視点→Tripo→Blender→骨格・ウェイト・表情・揺れ→VRM1.0。外部エージェント、アカウント、段階確認が必要。|12/14で検証手順と公開Skillsを参照。クラウド依存およびVRM専用のため主生成器には不採用。|
|[Build VRoid Character](https://github.com/Sunwood-ai-labs/build-vroid-character-skill)、[工程ガイド](https://github.com/Sunwood-ai-labs/build-vroid-character-skill/blob/main/references/vroid-production.md)|形状優先、UV合わせ、各方向キャプチャ、表情・動作QA、ファイル検査をまとめた手順。単独の生成エンジンではない。|05-12の工程・品質ゲートに採用。既存のUVとネイティブテクスチャ機能を使う。|

## C. 追加調査
|名称・資料|判定|
|---|---|
|[StdGEN](https://github.com/hyz317/StdGEN) / [研究ページ](https://stdgen.github.io/)|CVPR 2025、全身イラストから姿勢正規化・多視点推定・意味別3Dメッシュ生成。半身・実写・背景に制約。公開重みは研究用途との記載。VROID生成器ではない。02で利用条件とWindows/GPU動作を確認したうえで06/07の補助形状候補にする。|
|[CharacterGen](https://github.com/zjp-shadow/CharacterGen) / [論文プロジェクト](https://charactergen.github.io/)|SIGGRAPH 2024、2D多視点と3D生成の公開推論。Blender/three-vrm描画コードあり。裏側推定の比較候補。直接VROID出力不可。|
|[PAniC-3D](https://github.com/ShuhongChen/panic3d-anime-reconstruction)|CVPR 2023、アニメ顔・頭部復元。全身対応ではなく、環境移植負担もある。顔・髪の比較候補。|
|[ECON](https://econ.is.tuebingen.mpg.de/)、[SiTH](https://ait.ethz.ch/sith)、[PIFuHD](https://github.com/facebookresearch/pifuhd)|実写人物の衣服を含む3D形状推定。SiTHは背面生成とテクスチャ復元。PIFuHDは古いPyTorch世代・非商用ライセンス。いずれもネイティブVROIDではない。主経路より優先しない。|
|[Qwen3-VL 8B Instruct](https://ollama.com/library/qwen3-vl:8b-instruct)、[Pydantic AI MCP](https://pydantic.dev/docs/ai/mcp/client/)|既存の画像理解・MCP呼び出しを継続。ローカルで実際に画像とツール呼び出しを同時処理できるかは02で検証。AI自己申告を品質判定にしない。|
|[SciPy differential_evolution](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.differential_evolution.html)|既存の範囲付き最適化。実際のネイティブパラメータとレンダリング誤差を目的関数にする候補。少数変数で探索時間を測る。10で評価。|
|[VRM Add-on for Blender](https://github.com/saturday06/VRM-Addon-for-Blender)、[VRM公式仕様](https://github.com/vrm-c/vrm-specification)|VRMのインポート・検査・骨格/表情/揺れの仕様確認。12の独立検証候補。|
|[VRoid Reference Overlay](https://github.com/surcenvtuber/VRoid-Reference-Overlay)|手作業の比較補助。自動変換ではなくBAT起動のため主UI不採用。|

## D. 現行VLOIDのコードとの照合
既存ファイル: app.py, anime_worker.py, seethrough_adapter.py, auto_generate.py, reference_pipeline.py, vroid_export.py, setup-*.ps1, launcher/Program.cs。
現状は複数AIの接続コードとGUIを先行作成した状態。
- 実推論はMediaPipeの空画像テストのみ確認。Animeモデルロードは合格だが有効な顔を検出する画像の検証未実施。
- See-through、VRoidネイティブ操作、Qwen3-VLの画像+ツール実行は未実証。
- 現行ALLOWEDは髪・テクスチャ・表情の公開ツールを十分含まず、名前も実機列挙で確定していない。
- レビューの呼び出しだけで合格にしない。客観比較と保存再開が必要。
- upstream mainの可変参照、ランタイム更新、外部キャッシュ/設定書き込み、モデル取得条件を02で確認。利用条件未確認のコードやモデルは配布物に同梱しない。
- 現行GUIは起動ランチャー＋ブラウザ。生成画面の品質・3D表示は13で検証。

## E. 02以降への引き継ぎ
02は既存技術単位で再現可能な試験を作る。比較対象・入力・取得リビジョン・実行環境・出力・所要時間・ピークRAM/VRAM・エラー・フォルダ外書き込みを記録する。
最低限: MediaPipe実写の陽性/陰性、Animeの正面/斜め、See-through実PSD、ローカルAIの画像+ツール、VRoid専用コピーのdoctorとツール列挙、CustomItemForgeの実アイテム検査、VRMビューア。
正規VRoid対応ビルドとCUDA実機が必要な工程はクラウドCIだけで合格にしない。
03では全ネイティブAPIを部位と処理順に対応付ける。05-08では既存機能が不足する箇所だけ追加調査する。10では顔/身体ランドマーク誤差・シルエットIoU・色差・多視点の評価候補を実測で選ぶ。14では複数の画像と入力品質別の成否を集計する。

## 工程01の判定
当初9候補と追加技術の公開資料による方式比較・採否・引き継ぎ記録を実施。
未確定: 全ソースの詳細監査、取得コミット固定、モデル別利用条件、実行時互換性・精度・速度。実機結果は工程02で記録する。
資料調査版は完了。技術採用の最終確定は工程02/03の合格を条件とする。

## 工程境界の訂正
工程02は技術検証と採用判定を行う。完成アプリの実機総合検証は14、個別接続の確認は各実装工程へ移す。現行の選定結果は [02-validation.md](02-validation.md) を参照。
