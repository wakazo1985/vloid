# 工程02 — 公開コードの技術検証・採用判定

## 現行判定（旧判定を訂正）
工程02の目的は公開コードの機能・実行可能性・採用可否を確認し、実装に必要な技術を選ぶこと。完成アプリの実機動作、GPU実測、再現精度、総合品質をここで必須にした旧判定は取り消す。
**工程02の技術選定は完了。** 未実行の技術は合格とせず、条件付き採用・参照のみ・保留に分類した。Qwen3-VLの実推論はCI実行中であり、採用条件の確認は接続実装時に必要。工程03の開始を妨げない。

|技術|確認結果|選定|
|---|---|---|
|VRoid Character MCP|Windows CI、上流1236テスト、158スキーマ、507ファイル整合性、固定版追試成功|主エンジン採用|
|VRoid Studio MCP / VRoid MCP Bridge|公開機能と主エンジンの移植方針を確認、個別の実行未確認|移植済み機能を03で対応付ける。重複導入しない|
|MediaPipe|写真・空画像実推論、顔478点の公式期待座標比較成功|採用|
|Anime Face Detector|YOLOv3/Faster R-CNN実推論成功、同一画像でYOLOv3が高速|YOLOv3採用、精度の優劣は未確定|
|See-through|公式推論CLIと低VRAM方式確認、PSD読込テスト成功、モデル推論未実行|条件付き採用、04で接続検証|
|psd-tools|実PSD読み込み・レイヤー抽出テスト成功|採用|
|Qwen3-VL / Ollama / Pydantic AI|ライブラリimport成功、実モデル画像+ツール試験実行中|条件付き採用、05で接続成立を確認|
|CustomItemForge|取得時認証エラー、実行不能|保留。11で上流ネイティブ保存・再読込による代替を検証|
|Charakuru / Build VRoid Character|制作工程資料確認、単体エンジンとしての実行未検証|工程・品質確認手順のみ参照|
|StdGEN / CharacterGen / PAniC-3D / ECON / SiTH / PIFuHD|公開仕様上は外部メッシュ生成で直接VROID編集に対応しない。実行比較未実施|主経路には不採用。06〜08で必要時のみ補助候補を比較|
|SciPy / Blender VRM Add-on|公開機能確認、VLOID連携未実行|10/12の条件付き候補|

## 後工程へ引き継ぐ検証
- 03: 固定版の公開ツール全158件を機能・入力・出力・前提条件・既存アプリの使用状況に対応付ける。
- 04〜12: 各機能実装時に接続・入出力・個別機能を検査。条件付き技術の採用を確定する。未実行の技術を合格として扱わない。
- 14: 対応VRoid StudioとRTX 5070 Ti搭載Windows環境で、全体動作、GPU/RAM実測、複数画像の生成品質、ファイル再編集、フォルダ外書き込みを検証する。
- 15: 不具合修正、回帰検査、軽量化、配布。

## 検証履歴（以下は旧判定を含む記録）
旧記録の「工程02未完了」「実機必須」は上記の現行判定によって置き換える。測定値・CI結果・実行未確認事項は保存する。

状態: 未完了。2026-12-11 時点の確認記録。
アプリ本体と配布EXEは変更しない。追加したのは検証コード・CI・本記録。

## 実行済み・結果確認済み
既存CI https://github.com/wakazo1985/vloid/actions/runs/48745239771
- WindowsでPython依存関係導入・MediaPipeモデルロード: 成功。
- 空画像の実推論で顔0・身体0: 成功。
- Anime Face Detectorのモデルロード: 成功（陽性推論とは区別）。
- 実PSDファイルの作成・読み込み・レイヤープレビュー: 成功（See-through推論ではない）。
- Pydantic AIとPSDライブラリのimport: 成功（Qwen画像+ツール実行とは区別）。
- アプリの既存単体テスト: 成功。VRoid実機を使わないテストはネイティブ操作成功の証拠ではない。

## 今回追加・実行開始
1. tests/roadmap02.py / .github/workflows/roadmap02.yml
   https://github.com/wakazo1985/vloid/actions/runs/48746412145
   - 公式サンプル portrait.jpg / pose.jpg: 現行アプリ経由の実推論で478点/33点を確認する。各3回、所要時間を記録。
   - 空画像: 誤検出なしを確認。
   - Anime Face Detector公式サンプル: YOLOv3とFaster R-CNNを各3回実推論、全検出の28点・有限値・検出数・ロード時間・推論時間を比較。
   - 検出された顔の切り抜きで現行anime_workerの実推論・オフラインキャッシュ動作を検証。
   - 入力SHA-256、パッケージのバージョン、OS、Python、結果JSONを成果物として保存。
   - 注意: 上流例画像は1例のみ。切り抜きは検出結果に依存するため独立正解データではない。顔検出数・時間の比較は精度比較とは異なる。RAM/VRAM計測未実装。
   - 最終結果は未確認。実行中を合格扱いしない。
2. .github/workflows/roadmap02-cif.yml
   https://github.com/wakazo1985/vloid/actions/runs/48746555542
   - CustomItemForgeの上流を取得しコミットを記録、上流の指示に従いPython3.12でインストール、CLI --help、上流pytestを変更せず実行する。
   - JUnit XMLと取得コミットを保存。実物の.vroidcustomitemは上流の校正サンプルがgitignoreされているため、別途正規サンプルを用意する必要がある。
   - 最終結果未確認。

## 技術別の残件
|技術|実行済み|未実施・合格条件|
|---|---|---|
|MediaPipe|モデルロード、空画像推論|今回の正例結果確認、複数の正解付き画像で精度比較|
|Anime Face Detector|モデルロード|今回の実推論結果確認、正面・斜め等の独立正解データ比較|
|See-through|PSD読み込み基盤のみ|Windows CUDA実機で公式推論・PSD生成・レイヤー確認・VRAM計測|
|VRoid Character MCP|連携コードと資料確認|正規VRoid対応版の専用コピーでdoctor、ツール列挙、編集・保存|
|VRoid Studio MCP / MCP Bridge|資料・移植範囲確認|実APIの互換性と移植機能の実動作比較|
|CustomItemForge|資料確認|上流CI結果・実アイテム検査|
|Charakuru / Build VRoid Character|資料確認|採用する工程を実際の成果物で検証|
|Qwen3-VL / Pydantic AI|ライブラリimport|ローカルモデルで実画像+ツール呼び出し・MCP応答|
|StdGEN / CharacterGen / PAniC-3D / ECON / SiTH / PIFuHD|資料比較のみ|候補のGPU実測、利用条件確認、VROID経路と適合性の比較|
|SciPy / VRM Add-on for Blender|資料のみ|実パラメーター最適化・VRM独立検証|

## 判定
工程02未完了。Windows標準GitHub-hostedランナーには使用者のRTX 5070 Tiや正規VRoid Studio対応版が存在することを確認できていない。GPU・VRoid実機・実アイテム検査はこのCIだけでは判定しない。
現在の合格済み項目は限定的。残りのテストの実行結果を回収し、実機条件を満たして実測するまでは工程02を完了としない。フォルダ外への書き込み監査・取得コミットの固定・モデル別利用条件も未完。

## 追試結果 2026-12-11 17:43 JST
AI実推論 run 48746412145: success。ジョブログ149851032329で測定値を確認。
|試験|検出結果|中央値（各3回、Windows CI CPU）|
|---|---|---|
|MediaPipe portrait.jpg|顔478点・身体33点|299.05 ms|
|MediaPipe pose.jpg|顔0・身体33点|239.22 ms|
|MediaPipe blank.png|顔0・身体0|未計測|
|Anime YOLOv3|44顔、各28点|8048.68 ms|
|Anime Faster R-CNN|38顔、各28点|8679.77 ms|
|Anime worker|切り抜き1顔28点、モデルキャッシュ使用|未計測|

検出数は精度ではない。アニメ同一サンプル上での速度比較に限りYOLOv3を継続する。正解ラベル・複数画像・RAM/VRAM未計測。オフラインフラグはネットワーク遮断監査ではない。
CustomItemForge run 48746555542: failure。ジョブログ149851529423でgit cloneが認証要求を受け、対話無効で失敗したことを確認。ソース取得不可のため保留。公開検索結果は過去の資料を示すが現在の取得可能性を保証しない。権限要求や非公開リポジトリの迂回は行わない。ネイティブカスタムアイテム保存・再読み込みを代替の検証候補にする（未実施）。

追加検証:
- .github/workflows/roadmap02-vroid.yml: https://github.com/wakazo1985/vloid/actions/runs/48747471865 。上流README記載の tools/run_checks.ps1 -Manifest を実行。ソース・スキーマ・JSテストの結果待ち。ネイティブ検査とは別。
- tests/roadmap02_local_ai.py / .github/workflows/roadmap02-ai.yml: Ollama/Qwen3-VL 8Bを実際に起動し、色画像を入力してPydantic AIのツールに正しい色引数が渡ることを検証。結果未確認。VRoid MCPとの実際の接続は別途必要。
- See-through: Windows向け公開ラッパー https://github.com/SuperFurias/see-through-windows を追加候補として確認。NF4/Blockswap比較候補。上流issueにWindows低VRAM時のRAM退避による低速化報告あり。RTX 5070 Ti 16GBでの実測は未実施。
工程02は未完了。アプリ本体・配布EXEに変更なし。

## 追加の実証結果
VRoid Character MCP run 48747471865: success。取得リビジョン a7fe1d0945b4691727cfabd7c0915dbaac64025f。成果物 roadmap02-vroid-source-results.zip 内の正式 checks.json を確認。
- Python 3.11.9、Node v22.16.0、git dirty=false。
- Python 1236件合格、158ツールスキーマ一致、507ファイルのマニフェスト一致、JS検査合格。
- native=false、native-domains はスキップ。実機成功と扱わない。
- Qwen3-VL run 48747528588 はモデル準備中で結果未確定。

## 実機診断GUI
tests/roadmap02_hardware.py と launcher/Program.cs に実機診断を追加。アプリの生成エンジンは変更していない。
- セットアップ済み専用labを対象に上流 doctor.py と check_native_domains.py --lab --json を実行。
- See-throughの公式サンプル assets/test_image.png で現行公式CLIを実行、PSDをpsd-toolsで実際に読み込む。ファイルハッシュ、経過時間、nvidia-smiによるデバイス全体のメモリ使用量を記録。プロセス専有VRAMとは区別する。
- output/roadmap02-hardware-*/ に結果・ログを保存。ユーザーの画像は不要。上流の初回モデル取得はネット接続を必要とする場合がある。
- GUI配布ビルド https://github.com/wakazo1985/vloid/actions/runs/48748334880 は未確認。
- 実機診断コード自体も未実行。CUDA/VRoid環境がない現環境で合格と判定しない。
- NF4、blockswap、独立正解付き精度、RAM、外部ファイル書込監査、その他未検証技術の比較は残件。
工程02未完了。

## 実機診断配布・座標回帰検証
- GUI run 48748334880: ビルド成功、配布成果物16502432944取得済み。ZIP全項目CRC検査成功、VLOID.exeとtests/roadmap02_hardware.pyを確認。GUIの実画面起動、ネイティブ操作、GPU推論は未検証。
- 上流の検証成果物から取得リビジョン a7fe1d0945b4691727cfabd7c0915dbaac64025f を再確認。現行セットアップはまだ可変mainを取得するため固定は残件。
- Google公開 portrait_expected_face_landmarks.pbtxt を使用する座標回帰テスト tests/roadmap02_reference.py を追加。公開テストと同じ正規化x/yの軸別許容差0.03、478点について最大誤差・平均距離・95パーセンタイルを記録する。独立した人手正解データではないため一般的精度は証明しない。ワークフロー .github/workflows/roadmap02-reference.yml を開始。結果未確認。
- Qwen3-VL run 48747528588 は引き続きモデル準備中。工程02未完了。

## 座標回帰の合格と再現性・診断判定の修正
- run 48748988071: 合格。顔478点、最大軸別絶対誤差0.005644559860229492、平均2次元距離0.001734495624642424、95パーセンタイル0.004443655511861211。許容軸別誤差0.03。画像寸法で正規化した値であり、一般的な認識精度ではない。
- 画像SHA256 a6f11efaa834706db23f275b6115058fa87fc7f14362681e6abe14e82749de3e、期待座標SHA256 fd4b0b80151f9ed1cec45b386a18a5d4adbbb97ba0eed19965b77cbd5029fc26、モデルSHA256 64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff。
- VRoid Character MCPの検証済みリビジョンを setup-vroid.ps1 と追試CIに固定。既存環境が別リビジョンなら上書きせず停止する。固定後のCI結果未確定。
- 上流の同リビジョンの check_native_domains.py を直接確認。VRMが存在しない場合はスキップしても上流はpassを返す仕様。VLOID診断はこの場合partialとし、全合格扱いを防止する。既存VRM検査は新規書き出しの検証ではない。判定の回帰テスト8件を追加したが結果未確認。
- 以前の配布ZIPには今回の修正は含まれない。最新版のビルド結果未確定。
- GPU・VRoid実機結果は未取得。工程02未完了。

## 固定リビジョン追試・診断回帰テスト
- 固定版VRoid Character MCPの再取得と公開元検証 run 48749853782 は成功。実機なしの上流検証である。
- VLOIDの診断判定回帰テスト8件は run 48749903301 の該当ステップで成功。その他のCIステップは確認時点で実行中。
- 診断修正後のGUIビルド run 48749861276 は成功。
- See-through公式READMEと公式スクリプトを確認し、実機診断にbf16+group offload、NF4、blockswapの3方式を追加。共通公式サンプル、seed 42、解像度1280、深度768、LayerDiff 30ステップ。既存生成機能は変更しない。
- NF4は公式requirements-inference-bnb.txtから依存関係を同じローカルvenvに導入。方式ごとの成否、PSDのレイヤー情報、実行時間、GPUメモリサンプルを保存する。取得/初期準備込みの時間をウォーム推論速度と混同しない。
- 3方式比較を含む最新GUIビルド run 48750311971 は結果未確認。GPU実測は未実施。
- Qwen3-VL run 48747528588 はモデル準備中のまま。結果未確定。
- 公式参考資料 https://github.com/shitagaki-lab/see-through#low-vram-users 。公開元のVRAM目安とVLOID実測値を区別する。
- 工程02未完了。実機診断の結果回収が必要。その他の3D生成候補の動作比較と精度・RAM・外部書き込み監査も未実施。
