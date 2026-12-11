# 工程05 — 顔・目・体型の自動生成

## 実装内容
- 固定版VRoid Character MCPの --variant F00/M00、get_status、list_parameters、set_parametersを利用。ネイティブ形状・色の独自実装なし。
- face_body_fit.py: Ollama公式 /api/chat structured output に参照画像とネイティブ候補を渡し、初期テンプレートと顔・身体・顔色の編集候補を提案。F00/M00のみ許可。テンプレートは形状選択であり人物属性の断定ではない。
- 実セッションから全ページのID・型・上下限・現在値を取得。未知ID、非有限値、範囲外、重複、カラーの重複バインド、古いtoken、部分適用を拒否。身長の絶対値は単一画像から推定しない。
- set_parametersのok/settled/model_token/appliedを確認し、再取得した値と比較。変更なしは unchanged。変更前、AI提案、結果、変更後を個別JSONとして保存。
- auto_generate.py: 同一MCPセッションの先頭に工程05を追加。後段の既存髪・衣装処理から顔・体型・カラー・モデル置換を制限。髪色の専用制御は06。後段の包括的保存制御は11で整備。
- 前回のQwen CIで確認した ModuleNotFoundError: httpx を現行Pydantic AI v2のhttpx2に変更。実推論成功は未確認。
- 参照: https://github.com/froz3ncore/VRoid-Character-MCP/blob/a7fe1d0945b4691727cfabd7c0915dbaac64025f/vroid_mcp/tools_parameters.py
- https://docs.ollama.com/capabilities/structured-outputs
- https://pydantic.dev/docs/ai/api/pydantic-ai/mcp/

## 検証
- 初回の工程05模擬MCPテスト8件: run 48755899382 の該当ステップ成功。実機の代用ではない。
- 追加のF00/M00検査を含む追試: https://github.com/wakazo1985/vloid/actions/runs/48756099615 および 48756130907 は全ステップ成功。工程05の9件の検査、既存テスト、ランタイム・SDKのimport検査、工程04の実写真解析も成功。
- Qwen3-VL実画像＋ツール呼び出し・テンプレート選択・構造化パラメーター提案の再試験: https://github.com/wakazo1985/vloid/actions/runs/48756130957 。確認時点でモデル準備中、推論結果未確定。テスト用カタログは架空のfixtureであり、実VRoid IDや画質を実証しない。

## 未確認事項
実際のQwen推論とMCP連携、個別ネイティブ編集、顔と目の造形一致、身体比率の精度は未確認。目のテクスチャの再現は08、画像比較による自動修正は10、実機総合検証は14。工程05はコード実装済みだが、追加の接続検査結果が残る。
## 接続契約の再確認
Pydantic AI v2.80.0 の公開ソースで MCPToolset.direct_call_tool の引数、構造化応答のdictへの変換、ネストされたセッションの参照カウント管理を確認した。固定版VRoidの runtime_edit.py、bridge.py、agent/parameters.js、agent/operations.js にて mode/model_token、パラメーター範囲・editable、settled と applied の戻り値を照合した。ソース照合は実機での連携成功の証明ではない。
