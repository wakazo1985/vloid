# モデル取得追加調査 2026-12-14
SiTH 固定版6401549120a4a6246b5cb4a10d8c3e1b2d9e8c7dのtools/download.shをGitHub APIで実取得（blob 9f42e3f859608e505022dcaaacda9e51403a65f1）。
直接取得先:
- https://files.ait.ethz.ch/projects/SiTH/recon_model.pth
- https://files.ait.ethz.ch/projects/SiTH/save_smplerx.pth
- https://huggingface.co/hohs/SiTH_diffusion (CVPR 526 scans,512)
- https://huggingface.co/hohs/SiTH-diffusion-2000 (512)
- https://huggingface.co/hohs/SiTH-diffusion-1K (1024)
SMPL-Xは別途配布条件・登録、data/body_models/smplxに配置。元READMEではUbuntu22.04、PyTorch2.1、CUDA12.1、RTX3090での試験。Windows11/RTX5070Ti適合を保証しない。現行ネイティブVRoid生成の代替にはしない。
コンテナの外部DNS失敗を確認。SiTHモデル本体未取得、サイズ/hash/モデル利用条件/動作未確認。現行依存であるSee-through/Qwen3-VL/MediaPipe等を優先し、上記は研究用候補。GitHubのモデル本体再配布なし。ロードマップ・製品コード・合否変更なし。
