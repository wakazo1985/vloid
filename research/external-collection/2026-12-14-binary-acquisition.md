# 2026-12-14 学習済みモデル取得追補
SiTH 公式 tools/download.sh をGitHub APIから実取得 (blob 9f42e3f859608e505022dcaaacda9e51403a65f1)。
- https://files.ait.ethz.ch/projects/SiTH/recon_model.pth
- https://files.ait.ethz.ch/projects/SiTH/save_smplerx.pth
- https://huggingface.co/hohs/SiTH_diffusion (526 scans, 512)
- https://huggingface.co/hohs/SiTH-diffusion-2000 (2000+ scans, 512)
- https://huggingface.co/hohs/SiTH-diffusion-1K (4000+ scans, 1024)
公式README https://github.com/SiTH-Diffusion/SiTH のモデル一覧およびダウンロードスクリプトと照合。ETHのrecon_model.pthは実行コンテナcurlがDNS解決エラー exit 6、重み本体未取得。SMPL-Xは別途配布・条件あり。モデルを取得したとは報告しない。ネイティブVROID編集・VRMリグ互換の合格証拠とは別。無断課金、製品コード・ロードマップ変更なし。