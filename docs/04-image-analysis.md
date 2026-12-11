# 工程04 — 写真・イラストの自動解析

## 実装
- 写真: MediaPipe Face Landmarker / Pose Landmarker に加え、Google公式の Image Segmenter (selfie_multiclass_256x256) を利用。背景、髪、身体の肌、顔の肌、衣服、その他の6分類。各領域のピクセル数、bbox、画像面積比、分類信頼度平均、透過PNGを保存する。
- イラスト: Anime Face Detector YOLOv3 + MediaPipe Pose + See-through公式CLI。PSDの非グループレイヤーをpsd-toolsで読み込み、RGBA画像、元レイヤー名、bbox、PSDキャンバス寸法、出典を保存する。見えない部分の推定は観測データと区別する。
- app.py の analyze_full に統合。解析・自動生成で同じ入力正規化、解析JSON、レイヤー情報を利用する。
- 以前の32レイヤーでの打ち切りを廃止。256レイヤーを超える異常入力は明示的に失敗させる。画像は最大25MP、解析入力最大2048px、PNG/JPEG/WebPを対象とする。
- output/analysis-*/ または output/avatar-*/ に入力、evidence.json、パーツPNG、番号付き一覧プレビューを保存。元のファイルは変更しない。
- GUIの解析ボタンを更新。顔・身体・パーツ名の表示に対応。UI全体の制作・統合は13。

## 公開技術
- https://developers.google.com/edge/mediapipe/solutions/vision/image_segmenter
- https://developers.google.com/edge/api/mediapipe/python/mp/tasks/vision/ImageSegmenterOptions
- https://github.com/shitagaki-lab/see-through
- https://github.com/hysts/anime-face-detector
- https://github.com/psd-tools/psd-tools

## 検証
工程02で確認済み: MediaPipe実画像478点・33点、顔期待座標との比較、Anime Face Detector実推論、PSD読み込み。
今回: tests/test_stage04.py で公式人物写真の実推論と6分類、髪・顔・衣服の検出、マスクと領域数の一致、保存JSONの一致、35レイヤーの保持、分類失敗時のエラー、無効モードを検査する。
CI: https://github.com/wakazo1985/vloid/actions/runs/48752015649
CI全ステップ成功。工程04の新規検査4件はすべて合格。See-through実推論はGPU環境での確認が必要。

## 制約
写真のクラスは可視領域の分類であり衣装種類やアクセサリーの個別認識、裏面、三次元形状を確定しない。「その他」はアクセサリー確定ではない。イラストのPSDは推定レイヤーであり実測形状ではない。MediaPipeのイラスト身体推定は未評価。生成モデルの品質は後工程。
Qwen3-VLの前段階テスト run 48747528588 はモデル準備に成功したが、実画像＋ツール実行時に ModuleNotFoundError: httpx で失敗。05の接続実装へ引き継ぐ。04の解析処理とは別問題。
## 確定結果
run 48752015649 / job 149869862741 のログを確認。新規4件合格（3.244秒、テスト全体の時間）。
写真の分類ピクセル数: 背景412422、髪11101、身体肌17521、顔肌48333、衣服348337、その他1966。合計839680。各透過PNGのアルファ領域と分類数の一致、顔478点、JSON保存一致、PSD35レイヤーの出力を確認。正解マスクによる精度評価ではない。
工程04の解析接続・CPU側個別検証は完了。See-throughのGPU実推論は未実施であり条件付き実装のまま、14の総合検証に残す。