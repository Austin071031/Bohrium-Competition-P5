# v1.3.0-合规打包

| 项 | 值 |
| --- | --- |
| 挑战 ID | challenge-5c918ff0 |
| Attempt ID | 150002 |
| 方向 | 合规打包（机制与 v1.2.0-归并复交逐字节相同；只改提交包形态，按平台 `required_paths` 交付） |
| 归因父版本 | v1.0.0-探针（attempt 137450，终分 67.6667，唯一出分记录） |
| 机制底稿 | v1.1.0-归并溯源（attempt 148315，`evaluation_error` / `JudgeUnavailable`，未形成分数） |
| 包形态底稿 | v1.2.0-归并复交（attempt 149102，同一 `JudgeUnavailable`） |
| 本地检查前退出码 | 0 |
| 本地检查后退出码 | 0 |
| 状态 | 已出分 |
| 得分 | 73.3333 |
| 查询命令 | `playground status --attempt-id 150002 --json`（2026-12-08 16:38 北京时间复核，状态与得分未变） |
| `--model` | `deepseek-v4.1-flash-1017`（取自本会话真实轨迹 `request/context` 与 `assistant/message.source`） |
| `--harness` | `dsh`（与本账号同环境已出分 attempt 149756 / 149786 一致） |
| bundle sha256（正式提交返回） | `f2e1dc5d218dacf68900dc3f9de8b6bd231c9452522fa60b7e34af7dae78cc23` |
| bundle bytes（正式提交返回） | 1177443 |
| bundle sha256（dry-run 打印） | `36929f5e7b4856d05d0b953e01b7650c54bfdf21e705b5e154946653f5dabd4a` |
| bundle bytes（dry-run 打印） | 1177443 |
| native trace sha256 | `262b600651363a09221175a7cb3910f64e3769ee572ade70caf966097d6fca9a`（286004 字节，CLI 已把 `PLAYGROUND_TOKEN` 替换为 `<asp_TOKEN_REDACTED>`） |


<!-- platform-verbatim attempt=150002 -->
status：scored
score：73.3333
resultsJson.harbor_status：scored
resultsJson.harbor_reward：0.73333333
resultsJson.harbor_errors：0
scoringState.scoreIsFinal：true
scoringState.state：final
scoringState.displayScore：73.3333
non_scored_subtype：（空）
scoringState.zeroReason：（空）
outcome：partial
execStatus：completed
execLog：null
scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
createdAt：2026-12-07T13:33:15+00:00（2026-12-07 21:33 北京时间）
updatedAt：2026-12-07T14:28:30+00:00（2026-12-07 22:28 北京时间）
<!-- /platform-verbatim attempt=150002 -->

包结构修正生效：本份以 CLI `--outputs` 路径交付，包内含 `arm_manifest.json` 与 `traces/trace.jsonl`，未被路由到 standalone 评测，Harbor verifier 正常打分。相对归因父版本 v1.0.0-探针（137450，67.6667）提高 5.6666 分，为本账号本题最高终分。

## 为什么前两次没出分，本份改了什么

148315 与 149102 的 `execLog` 完全同型：`STANDALONE_INGRESS` 记录 `copied: true`、`files: 7`，随后 `Standalone evaluation failed: JudgeUnavailable`，`verifier return_code=1`、`timed_out=False`。两次包都是手工清洗的 zip，只有 `outputs/` 的 7 个文件；平台要求的 `arm_manifest.json` 与 `traces/trace.jsonl` 缺失，只能退到 standalone 评测。137450 能出分是因为走了 CLI 打包路径。

本份改用 CLI 打包路径：

```bash
playground submit --challenge-id challenge-5c918ff0 \
  --outputs 文献检索/多数据库联合检索/v1.3.0-合规打包/dist-outputs \
  --raw-messages trace-current.jsonl \
  --model deepseek-v4.1-flash-1017 --harness dsh \
  --bundle-out submission-arm-formal.zip
```

未使用 `--bundle`，未删 `results/`、`logs/`、`arm_manifest.json`、`characterization.json`、`submission.json`、`traces/`，打包后未改动 `outputs/` 内任何文件。

## 机制冻结核对（SHA-256）

| 文件 | v1.2.0-归并复交 | v1.3.0-合规打包（及 dist-outputs） | 结果 |
| --- | --- | --- | --- |
| `scripts/run.py` | `a946e41c44db1485…` | `a946e41c44db1485…` | 逐字节相同 |
| `scripts/merge.py` | `d8fac341927de2e6…` | `d8fac341927de2e6…` | 逐字节相同 |
| `resources/field_map.json` | `a13c25fefc8aeddb…` | `a13c25fefc8aeddb…` | 逐字节相同 |
| `examples/minimal-example.md` | `29671ba2424f1ddd…` | `29671ba2424f1ddd…` | 逐字节相同 |

逻辑、规则号、字段名、输出结构、退出码语义一律未动；`merge.py` 里 `evidence_records.method.version` 的字符串值仍为机制底稿的版本标识。本份改动的只有 `SKILL.md`（新增 Failure handling、Reusing and extending the field map 两节）、`README.md`（新增失败处置表、补全适用与不适用、写清版本关系）与 `CHANGELOG.md`。

## 包内条目清单（`unzip -l` 顶层，正式提交包 26 条）

| 顶层条目 | 条目数 | 说明 |
| --- | --- | --- |
| `outputs/` | 7 | `SKILL.md`、`README.md`、`CHANGELOG.md`、`scripts/run.py`、`scripts/merge.py`、`resources/field_map.json`、`examples/minimal-example.md` |
| `results/` | 7 | CLI 为平台写的同一份副本，文件集合与 `outputs/` 相同 |
| `traces/` | 2 | `trace.jsonl`（ARM 规范化轨迹，335515 字节）、`raw_messages.jsonl` |
| `arm_manifest.json` | 1 | `arm_version` 1.1，7 个 artifact |
| `characterization.json` | 1 | CLI 生成 |
| `submission.json` | 1 | 7 个产物的 sha256 |
| `raw_messages.jsonl` | 1 | 与 `traces/raw_messages.jsonl` 相同 |
| `execution/` | 1 | `run.log` |
| `logs/` | 1 | `run.log` |
| `Dockerfile` | 1 | CLI 生成 |
| `requirements.txt` | 1 | CLI 生成 |
| `src/` | 1 | `reproduce.py` |

## 打包闸门 9 条（全部通过）

对 CLI 打包结果逐条断言，正式提交包与「dry-run 包 + 两处允许的包后替换」两份都跑过，结论一致：

| # | 断言 | 结果 |
| --- | --- | --- |
| 1 | `outputs/`、`arm_manifest.json`、`traces/trace.jsonl` 三条同时在包内 | 通过 |
| 2 | `outputs/SKILL.md` 恰好一条；`outputs/` 下共 7 个文件；frontmatter `name` 只出现一次 | 通过（1 / 7 / 1） |
| 3 | `results/` 存在且文件集合与 `outputs/` 相同 | 通过（7 = 7，逐名相同） |
| 4 | `arm_manifest.json` 可 `json.load`；`arm_version` 1.1；`entrypoint`（`src/reproduce.py`）存在于包内；7 个 artifact 的 `path` 都能找到；`submission.json` 的 `sha256` 与解包后文件逐一相同 | 通过（7/7 哈希一致） |
| 5 | `traces/trace.jsonl` 非空；`raw_messages.jsonl` 与 `--raw-messages` 传入文件一致 | 通过（`trace.jsonl` 335515 字节；`raw_messages.jsonl` = CLI 的 `session_start` 头 + 传入的 386 条轨迹记录，顺序一致，唯一差异是 CLI 把 `PLAYGROUND_TOKEN` 值替换成 `<asp_TOKEN_REDACTED>`） |
| 6 | 解包后无符号链接 | 通过（0 条） |
| 7 | `outputs/` 内每个文件 ≤ 500KB、合计 ≤ 2MB、UTF-8 可解码、无 `__pycache__`/`*.pyc` | 通过（最大 `scripts/merge.py` 58345 字节，合计 130003 字节） |
| 8 | 整个 zip ≤ 2MB | 通过（1177443 字节） |
| 9 | 无 `GITHUB_URL.txt`；无 `results/` 之外的重复大文件 | 通过（无 `GITHUB_URL.txt`；>100KB 的条目只有 `outputs/`、`results/`、`traces/` 与 manifest 声明的 `raw_messages.jsonl`） |

### 两处包后改动（都在 `outputs/` 之外）

| 项 | 内容 |
| --- | --- |
| `src/reproduce.py` | 换成真实入口：定位 `/skills/weekly-skill`（缺省回退包内 `outputs/`），在 `/input` 上调用 `scripts/run.py`，结果写 `/app/output`，`--input/--work/--output` 可覆盖，失败返回非 0 |
| `characterization.json` | `independent_characterization_pending` 换成真实失败模式六条（`missing_database`、`empty_source`、`grey_zone_not_merged`、`degraded_source`、`unresolved_field_conflict`、`merge_module_failure`），`envelope` 结构保留 |

替换后重打的包保留全部 CLI 已生成条目，只换这两个文件的内容，9 条闸门复跑仍全过（该包 sha256 `f180f3b082494f56254bd1f0803f674ad5bf6dbddcd8d36c0171664a2eab0e76`、320008 字节，仅作闸门核验对象）。**正式提交走的是 CLI 重新生成的包**（sha256 `f2e1dc5d…`，9 条闸门同样全过），CLI 会在这份包里重新写入它自己的 `src/reproduce.py` 与 `characterization.json`；两者都不进 `arm_manifest.json` 的产物哈希，`outputs/` 的 7 个产物完全一致。

## 质量核验（本机实测值，不是自评）

夹具为本机自造、标明 EXAMPLE，不进提交包、不进期次仓库。检查脚本同时跑父版本（v1.0.0-探针）与本份。

| 断言 | 实测 |
| --- | --- |
| 每条 `records[]` 都有非空 `provenance.trace_chain` 与 `field_sources`，且 `field_sources` 的值是 `file:line` | 全部记录通过（脚本内逐条断言，覆盖 9 个案例产物） |
| 每条归并都有 `rule_id` | 全部记录通过；`minimal` 的三库记录为 `DEDUP-DOI`，单库记录为 `DEDUP-SINGLE` |
| 灰区对进 `dedup_review[]` 而不是被合并 | `fix-gray`：`record_count` 2、`merged_away_count` 0、`dedup_review[]` 恰好 1 条 `DEDUP-ARBITRATE`、两条都在 `records[]` 里 |
| `conflicts[]` 每条带保留值、被覆盖值、双方定位 | 全部通过；`fix-conflict`：1 条 `CONFLICT-PRIORITY`，`kept_value` 2020 / `dropped_value` 2021，`year_semantics` = print / journal_year，`delta_years` 1 |
| `coverage` 四个键都出现 | 全部通过（`per_db`、`single_db_only`、`missing_fields_by_db`、`expected_missing`） |
| `review_queue` 与 `human_review_item_count` 一致 | 全部通过（`fix-gray` 与 `fix-degraded` 各 1 条，其余 0 条） |
| `evidence_records.method.boundary` 三个对照对象齐全，不写分数 | 全部通过（`manual multi-database search`、`single-database agent`、`reference manager dedup`；`boundary` 文本内无分数模式） |
| 案例 `output_contract` 点名的字段全部有值，不留 draft | 全部通过（`检索结果` / `证据记录` / `状态说明` 三键在 8 个带 `case.json` 的夹具中都非空、非 draft；缺 `case.json` 的夹具没有契约，`status` 不是 `complete`） |
| `merge.py` 抛错注入 | 退出码 0，`status` 仍 `partial`，`notes` 有 `merge_failed`，产物退回父版本形状（无 `coverage`/`dedup_decisions`/`provenance`） |
| `minimal` 连跑 3 次 | `result.json` 逐字节相同 |
| `result.json` 字节数 | `minimal` 124292、`fix-dedup` 69844、`fix-conflict` 77363、`fix-coverage` 133338、`fix-gray` 103312、`fix-degraded` 78476、`no-case` 29169、`fix-empty` 57713、`example-crossdb` 117397 —— 全部远小于 512KB，无需截断 |

### 各夹具退出码

| 夹具 | 父版本退出码 | 本份退出码 |
| --- | --- | --- |
| `examples/minimal`（`case_id` 不变、DOI 精确两组身份与父版本一致、`status` 仍 `partial`、`record_count` 2 / `raw_record_count` 4 / `merged_away_count` 2） | 0 | 0 |
| 失败夹具 1 去重（父版本 2 条 → 本份 1 条，`DEDUP-TITLE-AUTHOR-YEAR`，`merged_away_count` 1） | 0 | 0 |
| 失败夹具 2 冲突（`CONFLICT-PRIORITY` + `year_semantics`，保留 2020） | 0 | 0 |
| 失败夹具 3 覆盖（`single_db_only` 含仅 EuropePMC 那篇并写明库名；`missing_fields_by_db` 与三库实际字段一致；`expected_missing` 含 `pubmed`，原 `missing_database` uncertainty 保留） | — | 0 |
| 灰区夹具（标题同、第一作者姓不同：不合并） | — | 0 |
| 降级夹具（坏 JSON：`degraded_sources[]` 1 条，`coverage.per_db.publisher.parse_failure_count` 1，其余照常归并成 1 条） | — | 0 |
| 缺 `case.json`（结果文件仍在、`status` 不是 `complete`、记录仍归并） | — | 0 |
| 空来源夹具（`message.items` 为空：`uncertainty` 记 `empty_source`，`coverage.per_db.crossref` 文件数 1 / 解析记录数 0，另一文件照常交付） | — | 0 |
| EXAMPLE 跨库对照（父版本无 `dedup_decisions`/`coverage`；本份每条归并带 `rule_id` 与 `file:line`） | 0 | 0 |
| 确定性（`minimal` 连跑 3 次） | — | 0, 0, 0 |
| 归并失败注入 | — | 0 |

本机共 18 次脚本运行（父版本 4 次、本份 14 次），退出码全部为 0；本地检查前与检查后退出码均为 0。

## 提交时机检查

提交前取本账号最近 3 条 attempt，逐条 `playground status`：

| attempt | 题目 | harbor_status | scoringState | `JudgeUnavailable` | updatedAt |
| --- | --- | --- | --- | --- | --- |
| 149793 | challenge-9562cc8d | scored | final / scoreIsFinal=true / 72.6667 | 无 | 2026-12-07T10:13:58Z |
| 149786 | agent-6aefb2fd | scored | final / scoreIsFinal=true / 58 | 无 | 2026-12-07T09:43:34Z |
| 149756 | challenge-a0e888fa | scored | final / scoreIsFinal=true / 66.3333 | 无 | 2026-12-07T07:52:33Z |

最近 3 条全部正常出分，无近 2 小时内新增的 `JudgeUnavailable`；本题上一条 `JudgeUnavailable` 为 149102（updatedAt `2026-12-07T03:04:24Z`，距提交 >10 小时）。判为健康窗口，直接提交。

## 若仍是 JudgeUnavailable

本份与 148315、149102 的区别是包结构完整（闸门 1–5 已对正式提交包断言，26 条条目含 `arm_manifest.json` 与 `traces/trace.jsonl`）。若仍报同一错误，不再交第 5 次，改为并排贴三条 `execLog` 与本次 `unzip -l` 清单交人工判断。
