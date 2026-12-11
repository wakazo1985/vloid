# VLOID — 画像からVRoidへ
開発版 0.3.0 / Windows x64 / ローカル実行

目的: 人物写真・イラストから編集可能な .vroid と配信用 .vrm を自動生成する。
画像解析とローカルAIによるネイティブVRoid編集・出力の実験版。実機検証前のため完成版ではない。

## 起動（GUI版）
GitHub Actions の Windows GUI package から VLOID-Windows-x64 をダウンロード・展開し、VLOID.exe を起動します。
初回は画面で正規VRoid Studioのフォルダを選択してセットアップを実行します。イラスト解析を利用する場合はチェックを付けます。
以後は「アプリを起動」で既存のブラウザ操作画面を開きます。CMDの操作は不要です。出力・ログのフォルダも画面から開けます。
初回のネット接続は必要。管理者権限・.NETの事前インストールは不要な設計です。VRoid実機生成は未検証です。
以下のCMD名は従来の開発者向け手順であり、GUI配布ZIPには含まれません。

## フォルダ完結
runtime/ に Python、uv、依存ライブラリ、キャッシュと一時ファイル。
models/ にモデル、output/ に解析結果、logs/ にログ。
外部VRoid Studioの自動制御は未実装。今後、ユーザーが用意したVRoidの専用コピーを engine/VRoidStudio/ に置く方式を検証する。
OS・ブラウザ自体のキャッシュなどはアプリによる完全な制御ができない。
移動した場合は setup.cmd を再実行する必要がある場合がある。

## 完成条件
1. 写真とイラストで顔・全身・髪・衣装解析を比較検証。
2. VRoidの専用コピーで内部制御の実機検証。既存モデルを変更しない。
3. 形状・色・テクスチャの適合と見えない部分の推定。
4. 正面・側面・背面プレビューの誤差評価。
5. .vroid 保存→VRoid Studioで再編集、.vrm 出力→骨格・表情・物理演算検証。
6. Windows上で初回セットアップ・再起動・オフライン・フォルダ内保存を確認。
各工程で未検出や未実装を成功として表示しない。

## 技術資料
- MediaPipe Face/Pose Landmarker: https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python / https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python
- イラスト顔検出候補: https://github.com/hysts/anime-face-detector
- VRoid制御候補: https://github.com/brainrom/vroid-studio-mcp （VRoid 2.14.0向け）
- VRoid髪・衣装制御候補: https://github.com/froz3ncore/VRoid-Character-MCP
- 代替候補: https://github.com/mcjo79/vroid-mcp
上記のVRoid連携コードは非公式。取り込み、配布、互換性は別途検証する。

## イラスト顔解析
初回 setup.cmd の後に setup-anime.cmd を実行すると、hystsの公開済み anime-face-detector 0.1.0 とそのモデルを別環境に導入します。画面の画像種類をイラストに変更してください。顔28点の推論を公開ライブラリへ委譲します。CPU版を使用。モデル取得後の顔解析はオフライン設定です。動作・精度は未検証。詳細は docs/UPSTREAM.md。

## VRoid連携の準備
setup-vroid.cmd は既存の正規VRoid Studioの場所を確認し、上流VRoid Character MCPを engine/ に取得して、その prepare_lab.py と doctor.py を実行します。取得コミットを記録します。Node.js・Python環境もローカルに置きます。vroid-mcp.cmd は上流のstdioサーバー起動用です。画像からパラメータへの自動変換はまだ接続されていません。VRoid本体の実機検証は未実施です。

## See-throughによるイラストのパーツ分解
setup-seethrough.cmd を実行してから、画面の「イラストのパーツ分解（PSD）」を使用します。公式 inference_psd.py を無改変で呼び出します。CUDA 12.8のPyTorch 2.8を利用、group_offloadを有効にします。初回はモデル取得にインターネットが必要。output/ にPSD・中間出力・ログを保存します。GPU実機の検証は未実施。PSDはVRoidデータではありません。

## ネイティブ保存テスト
setup-vroid.cmd 後、check-vroid-export.cmd を実行します。上流 client_repl.py のバッチ機能で顔・身体パラメータ取得、3方向撮影、save_as、export_vrm を呼び出し、上流 vrm_inspect.py で出力を検査します。成功時は output/native-check-*/ に VROID・VRMをコピーします。元画像に合わせる処理ではありません。実機未検証です。

## 画像からVRoid自動生成（実験版）
setup.cmd → setup-vroid.cmd → setup-ai.cmd の順に実行し、start.cmd から画像を選んで「VRoid自動生成」を押す。Ollama Windowsスタンドアロン、Qwen3-VL 8B、Pydantic AI、VRoid Character MCPを利用する。既存のAI推論・ツール呼び出し・ネイティブ保存を直接使用する。初回モデル取得はネット接続が必要。生成時はlocalhostのみ、Ollamaのクラウド無効化、モデルとランタイムを同一フォルダに保存する。入力・出力・操作ログは output/avatar-*/。自動生成で写真のMediaPipe、イラストのAnime Face Detector・MediaPipe・See-throughを呼び出し、解析JSONとPSDのレイヤープレビューをQwen3-VLに渡す。イラストにはsetup-anime.cmd・setup-seethrough.cmdも必要。実際のネイティブ推論・保存、再オープン、再現精度は未検証。VRoidの独自衣装・特殊髪型の完全再現は保証しない。

## 一括セットアップ
setup-all.cmd は全セットアップを順番に実行し、失敗時に停止します。CUDA対応GPU、対応する正規VRoid Studioのコピー元、初回のネット接続が必要です。See-throughは初回推論時にもモデルを取得します。実機動作未確認です。
