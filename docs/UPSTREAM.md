# 公開コードの採用・検証状況
独自推論・独自VRoid形式書き込みは禁止。連携とUIに限定。

|技術|採用方針|現状|
|---|---|---|
|MediaPipe|写真・人体のランドマーク|既存実装、CIモデルロード成功|
|[Anime Face Detector](https://github.com/hysts/anime-face-detector)|v0.1.0の公開パッケージを直接呼ぶ|アダプター実装、推論未検証|
|[VRoid Character MCP](https://github.com/froz3ncore/VRoid-Character-MCP)|専用コピーのネイティブ編集・保存・VRM出力|導入・起動スクリプト実装、実機未検証|
|[VRoid Studio MCP](https://github.com/brainrom/vroid-studio-mcp)|プリセット・パラメーター制御|主エンジンに一部移植済みと上流LICENSING.mdが記載|
|[VRoid MCP Bridge](https://github.com/mcjo79/vroid-mcp)|VRM出力・髪・カメラ|主エンジンに一部移植済みと上流LICENSING.mdが記載|
|[See-through](https://github.com/shitagaki-lab/see-through)|公式inference_psd.pyでパーツPSD生成|公式CLI呼び出しとUI・ローカルセットアップ実装。GPU実機検証必要|
|[CustomItemForge](https://github.com/P3M-ACTF/CustomItemForge)|VRoid・カスタムアイテムの検査|未導入|
|[Charakuru](https://github.com/nanocle/Charakuru)|骨格・表情・品質確認工程を参照|外部Tripoとエージェントが必要、VRM専用、直接導入保留|
|[Build VRoid Character](https://github.com/Sunwood-ai-labs/build-vroid-character-skill)|UV・画角・動作の品質検証工程|手順参照、実行未検証|

VRoid Character MCPの対応バージョンは2.14.0または上流の許可ハッシュに一致する署名済み2.16.0。VRoid Studio本体は再配布せず、ユーザーの正規インストールから専用コピーを作る。上流のライセンスと第三者通知を保持する。独自推定パラメーターの捏造は行わない。
