# R01 — 公開コード・仕様・全体接続の再調査

調査日 2026-12-11。アプリ基準コミット ed34c061c357e627bf96fa0c190bac6382025aca、コードは監査時 ac7e861cf0edc135ddec37d97a437e9c5847a979 から変更なし。Gitツリー93コード/設定ファイル（製品48、試験35、CI10）。docs/log-audit.md の調査結果を再利用し、現行生成経路、動的呼出17箇所、主要上流API応答、VRM規格と配信公式資料を再照合。外部依存の全行監査・実機動作は未実施。

## 1. 採用技術・依存対応
| 技術 | 固定/現状 | 用途と実装 | 判定/次工程 |
|---|---|---|---|
| VRoid Character MCP | a7fe1d0945b4691727cfabd7c0915dbaac64025f、非公式連携、MCP 1.30.0 | setup-vroid.ps1, auto_generate.py, 工程05〜12 | 継続採用。上流応答と書込前条件をR05で検査。 |
| Pydantic AI | slim[openai,mcp] 2.80.0 | checked_mcp.py, auto_generate.py | 実SDKと独立MCP 1.30.0試験サーバーの通信CI 48780366630 合格。VRoid実機ではない。 |
| JSON Schema | jsonschema 4.25.1 | checked_mcp.py | 継続。R03でエラー相関と応答ログ、R05で分岐検証。 |
| MediaPipe | requirements.txt と setup.ps1 のモデル取得 | app.py, photo_parts.py, review_worker.py | 写真の実解析2件合格、イラストの身体精度は未保証。 |
| Anime Face Detector | 0.1.0 CPU | anime_worker.py | 顔28点。実モデルの公開例試験済、フル生成未確認。 |
| See-through | setup-seethrough.ps1 の取得SHA記録、torch 2.8.0+cu128 | seethrough_adapter.py, reference_pipeline.py | GPU推論・初回モデル取得・PSD出力はR09で実測。固定SHAの確定をR10で行う。 |
| Ollama / Qwen3-VL | Ollama latest取得、qwen3-vl:8b | auto_generate.py, face_body_fit.py | 実推論・VRAM負荷未確認。R03で応答/時間/モデルdigest記録、R10で版固定。 |
| Pillow / SciPy / scikit-image | setup-ai.ps1, requirements.txt | UV, 比較、補正 | 既存公開演算を継続。独自3Dエンジンは作らない。 |
| pixiv three-vrm / Three.js / Playwright | 3.6.1 / 0.186.0 / 1.56.1、Node22.16.0 | vrm-runtime-check.mjs, runtime_validation.py | 公式VRM1サンプルCI 48774402735 合格。R06/R07で検査強化、R08で両形式。 |
| Python logging / pathlib / tempfile / zipfile | Python3.11標準ライブラリ | R02〜04 | 既存標準機能で実装。ログ保存・原子的置換・ZIP、独自ライブラリ不要。 |
| Windowsプロセス管理 | .NET8 Process、Windows Job Objects候補 | launcher/Program.cs, ui_jobs.py | R04で所有プロセスだけを終了する方式を既存APIで試験し確定。 |

参照: https://github.com/froz3ncore/VRoid-Character-MCP/tree/a7fe1d0945b4691727cfabd7c0915dbaac64025f / https://github.com/pydantic/pydantic-ai/tree/v2.80.0 / https://github.com/pixiv/three-vrm/tree/v3.6.1 / https://github.com/hysts/anime-face-detector / https://github.com/shitagaki-lab/see-through / https://docs.python.org/3/library/logging.html / https://docs.python.org/3/library/os.html#os.replace / https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects （後三者はR02/R04実装時に詳細確認）。

## 2. 上流API契約の照合
上流パスは上記固定SHAの相対パス。現行コードは初回生成と別プロセス再読込で CheckedSession を通過する。158ツールの固定カタログを使う。静的監査CI 48776858187 は119固定箇所の名前・必須/未知引数を合格。17動的箇所は下表で式と引数を確認したが実行は未確認。型・範囲・応答・実機書込を一括合格とはしない。

| ID | 呼出/実装 | 上流根拠 | R05の期待値 |
|---|---|---|---|
| N01 | list_parameters / set_parameters、顔体型/衣装 | vroid_mcp/tools_parameters.py; agent/parameters.js | domain・scope・categoryの一致、完全ページ、appliedとsettled、再取得値。 |
| N02 | list_accessories / list_expressions | vroid_mcp/tools_accessories.py; agent/parameters.js | instances/expressions のidとmodel_token。範囲外書込拒否。 |
| N03 | list_hair_bone_groups / hair_bones | agent/parameters.js | groups[].id、hair_bones/{id}/{BoneCount,SpringRootRate,Stiffness,Gravity,ColliderRadius}、generationは非永続。 |
| N04 | list_texture_regions / list_texture_layers | agent/textures.js; vroid_mcp/texture_tools.py; texture_layer_state.py | region_id、native_type、part、images[].image_id/順序/layer_ids、state_sha256。image_idは画像パス構造をJSON化した文字列。 |
| N05 | export_texture_layer | vroid_mcp/texture_tools.py | lab/reviews以下のpath・sha256・bytes、正しいlayer。PNGと状態を照合。 |
| N06 | open_texture_editor / raster edits | vroid_mcp/texture_tools.py; texture_layer_state.py | 対応editor_mode、同一native canvas、fresh hash、bake_colors=false（衣装）、変更と復元。 |
| N07 | capture_review | vroid_mcp/runtime_capture.py:194以降 | edit mode、model_token、views、size、imagesはviewキーの辞書、baselineとMSAA、PNG hash。写真モードはscreenshotを使用。自動美観・衝突保証ではない。 |
| N08 | capture_body_reference | vroid_mcp/runtime_capture.py:43以降; body_reference.py | saves内ハッシュ、骨・位置・UV・三角形・ウェイト、同一モデル。 |
| N09 | save_as / open_character | vroid_mcp/runtime_edit.py:368以降; tools_parameters.py | ZIP CRC、非上書き、bytes/hash、attached_copy=false、新model_token、明示discard。 |
| N10 | export_vrm | vroid_mcp/runtime_ordinary.py:220以降 | version=0/1、完了+安定化、形式/内包データ、ハッシュ、失敗時Player.log。uncertain時に自動再試行しない。 |
| N11 | exit_vroid / cold startup | vroid_mcp/tools_session.py; runtime_session.py; server.py | stopped/pid/mode/graceful、別MCPセッション --model 指定、新プロセスと保存済み同一ファイル確認。 |
| N12 | vrm_inspect.py | tools/vrm_inspect.py | VRM版、humanoid missing_required/invalid_references、expressions、spring_bone.chains/joints/colliders、findings、サイズ/hash。構造検査であり配信合格ではない。 |
| N13 | SDK実通信 | tests/test_live_mcp14.py; checked_mcp.py | mcp1.30.0側からJSON Schema取得、異常型拒否、正常応答。CI合格、実VRoid全ツール一覧の一致はR09。 |

### 動的呼び出し17箇所（D01〜D17）
すべて現在の式を取得して確認。期待値は固定カタログおよびN01〜N12と一致。分岐ごとの正常/異常応答をR05試験に登録する。
| ID | ファイル:行 | 呼び出し・分岐 | 検査 |
|---|---|---|---|
| D01 | hair_detail.py:64 | list_parameters hair + scope/category + page | N01・ページ完全性 |
| D02 | hair_detail.py:108 | set_procedural_hair length/hair_count | 範囲・settled・configured読戻し |
| D03 | outfit_fit.py:127 | set_parameters scopeあり/なし | N01・applied |
| D04 | outfit_fit.py:51 | list_parameters scope/category 任意 | N01 |
| D05 | texture_fit.py:152 | recolor_texture_layer args+guard | N04〜06・色とalpha |
| D06 | texture_fit.py:164 | replace_texture_layer args+guard | N04〜06・PNG/hash |
| D07 | texture_detail.py:162 | preview_body_marks / preview_makeup_marks | mask_id/hash/marks、preview確認 |
| D08 | texture_detail.py:165 | paint_body_marks / paint_makeup_marks | preview同一、native_import再取得 |
| D09 | texture_detail.py:210 | preview_toenail_color | map_id/hash/nails |
| D10 | texture_detail.py:212 | paint_toenail_color | preview一致、既存layer保持 |
| D11 | assembly.py:74 | bound(name,args) | 任意の別モデルtoken拒否・全段階の実際のtool名と型 |
| D12 | review_fit.py:75 | capture_review baselineあり/なし | N07 |
| D13 | appearance_fit.py:61 | set_parameters hair scope/category、非hair | N01・復元 |
| D14 | raster_review.py:104 | set_texture_layer_state opacity | N06・state/hash |
| D15 | raster_review.py:107 | recolor_texture_layer 色 | N06・pixel readback |
| D16 | raster_review.py:128 | set_texture_layer_state rollback | N06・元状態復元 |
| D17 | raster_review.py:134 | replace_texture_layer rollback | N06・元PNG復元 |

## 3. ログ監査16項目の修正・合格基準
全項目の現行根拠は docs/log-audit.md の同ID。修正実装はR02〜04で行う。
| 試験ID | 工程 | 確認内容 | 期待値 |
|---|---|---|---|
| L01 | R02 | 解析前/中例外 | 受付前後からjob log、完全traceback、停止工程 |
| L02 | R02 | 強制終了/再起動 | 永続状態、未終了は中断、再実行なし |
| L03 | R03 | MCP送受信/拒否/失敗 | UTC時刻・相関ID・引数/応答・所要時間、秘密/画像除外 |
| L04 | R03 | list_tools/初期接続失敗 | 接続開始前からログ、例外原因 |
| L05 | R03 | 長いnative error | 診断応答の全文保存、表示のみ短縮 |
| L06 | R03 | Ollama HTTP/不正JSON/timeout | 応答本文、計測、モデル、例外 |
| L07 | R03 | review_worker stderr | 成否にかかわらず全文、終了コード |
| L08 | R03 | hand_nail補助stderr | 全文、終了コード |
| L09 | R03 | 複数jobのOllama起動 | job相関、ログ分離 |
| L10 | R02 | launcherログIO拒否 | 画面に明示、例外全文 |
| L11 | R04 | UI fetch/画像/poll失敗 | エラー可視化、永続診断 |
| L12 | R04 | ZIPとライブログ | 認証済み範囲、入れ子証跡と共通ログ、manifest、画像/成果物既定除外 |
| L13 | R02 | JSON保存中断/ディスクエラー | 旧正常状態保持、破損を正常扱いしない |
| L14 | R04 | timeout/cancel/強制終了 | 所有子孫停止、他プロセス維持、終了確認 |
| L15 | R03 | VRM loader例外/404 | stderr全文、失敗JSON、実行対象hash |
| L16 | R04 | 解析のみ/PSDのみ | 同じjob管理とログ取得 |
追加 L17 (R03): 上流 runtime_ordinary.py のVRM_EXPORT_FAILED は Player.log を明示。専用コピーの実ログパスを上流起動引数・プロファイル設定から確定し、元アプリと区別して取得する。見つからない場合は欠落を記録。

## 4. 配信仕様・採用アプリ（公式資料確認 2026-12-11）
VRM0と1は別仕様。VRM規格の必須条件とVLOIDの配信用必須条件は区別する。モデルの出力形式だけではトラッキング可否を証明しない。
| 対象 | VRM0.x | VRM1.0 | 採用用途 |
|---|---|---|---|
| VSeeFace | 対応 | 非対応 | 0.x互換試験。公式ページ記載1.13.38c4を候補とし実機版を記録。 |
| Warudo | 対応 | 対応 | 両形式の主要配信試験。インストール済み版・ビルドをR09で記録。 |
| Streamlabs Desktop | VRMを直接駆動する用途ではない | 同左 | Spout2取り込み、またはウィンドウ/クロマキー。ローカル録画で検査。 |
| three-vrm 3.6.1 | ローダー対応 | ローダー対応 | 自動駆動と構造・描画試験。実配信ソフトの代替ではない。 |

公式根拠:
- https://www.vseeface.icu/ （VRM0のみ、Spout2）
- https://docs.warudo.app/jp/docs/tutorials/data-folder （VRM0.x/1.0両形式）
- https://docs.warudo.app/jp/docs/tutorials/getting-started （トラッキング・Spout・背景透過）
- https://docs.warudo.app/jp/docs/assets/camera
- https://streamlabs.com/content-hub/post/vtuber-support-on-streamlabs-desktop （Spout2入力、VSeeFace）
- https://support.streamlabs.com/hc/en-us/articles/53398599968923-Get-started-with-Streamlabs-Desktop
- https://vrm.dev/vrm1/expression/ ; https://vrm.dev/univrm/blendshape/univrm_blendshape/
- https://vrm.dev/vrm1/humanoid/ ; https://vrm.dev/univrm1/vrm1_tutorial/lookat/
- https://vrm.dev/vrm1/springbone/ ; https://vrm.dev/univrm1/migrate_vrm0/feature/
- https://github.com/vrm-c/vrm-specification

## 5. 配信向けの合格条件（R06〜09）
| ID | 工程 | 検査 | 合格基準 |
|---|---|---|---|
| P01 | R06 | 母音 | VRM0 a/i/u/e/o、VRM1 aa/ih/ou/ee/oh。全5種それぞれ0→0.5→1→0、該当部位に変形、有限値、復元。バイナリ表情は規格の閾値どおり。 |
| P02 | R06 | まばたき | blink、左右blink_l/blink_r (0.x) / blinkLeft/blinkRight (1.0)。両目と左右独立、画像/モーフ証跡で反対側の誤動作検出。 |
| P03 | R06 | 感情 | joy/angry/sorrow/fun (0.x)、happy/angry/sad/relaxed/surprised (1.0)。全対象個別変形と復元。 |
| P04 | R06 | 視線 | LookAt Bone/Expressionの実際の設定に従い上下左右を確認。眼球・表情の方式混同なし。 |
| P05 | R06 | 表情混合 | 母音+瞬き+感情、VRM1 overrideMouth/overrideBlink/overrideLookAtの設定に従う。解除後の復元。意図的抑制を不具合としない。 |
| P06 | R07 | Humanoid | 形式別必須骨を公式規格で確認。頭・首・胴・腕・脚の実動作、任意骨の対応表、raw/normalized変換、有限値・ウェイト・復元。 |
| P07 | R07 | スキン変形 | 頂点/ウェイト参照・有限値、基準ポーズと複数関節駆動、関節崩れの描画証跡。 |
| P08 | R07 | SpringBone | 各対象chain/joint/colliderを確認、複数姿勢で駆動、有限値・収束・貫通の画像確認。揺れ不要対象は理由。 |
| P09 | R08 | MToon/材質/透過 | VRM版に応じたシェーダー、alpha、テクスチャ、前後左右実描画、背景透過。黒画面・欠落なし。 |
| P10 | R08 | 形式別自動試験 | 公開サンプル0.x/1.0、異常fixture、実生成ファイルを同一ランタイムで検査。両形式の結果区別。 |
| P11 | R09 | 実カメラ・マイク | 口パク5母音・左右まばたき・視線・頭/上半身を個別/混合で映像確認。手・全身は対応機材の範囲を記録、未測定は明示。 |
| P12 | R09 | 配信取り込み | Warudo両形式、VSeeFace 0.x、Streamlabs Desktopローカル録画で背景透過/クロマキー・画面・音声。公開配信不要。 |
| P13 | R09 | 安定性/性能 | 1920x1080、30fps設定、連続60分。クラッシュ/ハングなし、録画の欠落・音ズレなしを確認。描画/エンコード遅延とドロップ合計1%以下を暫定受入基準。GPU/RAM/VRAMピークと経過時間を記録。環境・計測方法を明示。 |
| P14 | R09 | 1枚生成→再編集→配信 | 写真/イラスト各2枚以上を独立入力、VROID再編集と両VRM出力のハッシュ一致。各画像の見た目と推定部位を記録。 |

P13の数値は公式仕様値ではなく本プロジェクトの提案受入基準。生成時間/メモリ上限は実測なしに断定しない。配信中生成を必須とはしない。

## 6. 新規確認事項・未確認点
- G01: vrm-runtime-check.mjs は expressionTrials.some で1表情、左上腕1本、全joint中の最大角度のみを合格判定。必要表情・骨・全chainの確認不足。R06/R07。
- G02: native_validation.py は all_visible_changes_observed を記録するのみ、全必要表情の成功を要求しない。R06。
- G03: native_output.py の no springs 許容は not hair のみ。髪の有無と揺れの要否が同一ではない。R07。
- G04: 外部ランタイムはCPU scene updateのみでMToon、透明度、貫通、実トラッキングを確認しない。R08/R09。
- G05: 公式VRM1サンプルだけのCIでVRM0.xの動作を保証できない。R08。
- G06: cold_validation.py はID/配列順完全一致を要求。上流のlayer APIは再読込後の再列挙を要求する。永続IDと再生成IDを区別する必要があるが、実際の変化は未測定。R05、R09。
- G07: cold reopenで旧pidのexit receiptは確認するが新pidの独立確認は未実装。R05。
- G08: READMEに外部制御未実装・自動変換未接続等の古い記述が残る。R10で実装/検証区別を更新。
- G09: native export失敗が指示するPlayer.logが現行ZIP対象外。L17、R03/R04。
- G10: 現行のMCP SDK実通信試験はecho 1ツールでありVRoid側158全ツール・応答・動的17経路を保証しない。R05/R09。
- G11: 外部配信ソフトの実機版、カメラ/マイク/手/全身機材の利用範囲はR09で実測記録する。未確認機材を仮定して合格にしない。

## R01の判定
仕様照合・採用候補・既存不具合対応・試験IDと期待値の整理は完了。R01の調査成果として登録。個別コード修正、動的呼び出し実行、全上流ソースの網羅監査、実機・配信合格は未実施。次工程R02。R02以降は各試験の実行証跡を要求し、R09で実機未確認項目を解消する。
