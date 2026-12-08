# v1.3.0-别名对照补键 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2bfd9194 |
| 赛道 | 资料管理 |
| 题目 | 科研资料库与文件管理 |
| Attempt ID | 150363 |
| 状态 | 已出分 |
| 得分 | 68.3333 |
| 方向 | 别名兜底 + 契约键补全 + 证据产物 + 基线对照 |
| 父版本 | 150131（v1.2.0-原样回退，终分 64.3333） |
| 父版链 | 150131(64.3333) ← 149386(0) ← 145575(0) ← 138898(68.6667) |
| 技能基线 | 期次仓库 `资料管理/科研资料库与文件管理/v1.0.0-初版`（22 个技能文件 = 138898 的 68.6667 字节 = 第四期 108118 的 v2.2.0） |
| 源提交 | b84a2045ff0df6b8bb62feae78fc7c929c6e5890（Academic-Document-Management，科研资料库与文件管理/v2.2.0-元数据正确性强化） |
| 16 未改文件 | 复制前 = 复制后 = 基线 `git hash-object` 全部一致（下表 16 行） |
| 6 改 2 新 | 逐文件 diff 摘要见下表；SKILL.md frontmatter 与基线逐字节相同 |
| 12 组夹具 | 两版各跑一遍，12/12 退出码 0/0；10 组六件主产物逐字节一致；f2/f4 为 P1/P2 预期增量（`parity_report.md`） |
| A–J 闸门 | 演示案例（f1 同构）A–J 全 PASS（下表）；`manifest.csv` 的 utf-8-sig+CRLF 为基线既有行为，按平台证据要求保留 |
| 最终 zip sha256 | 8031bed42fdddb670911dcff5e1788251cf0d5055a3efffe8a841f3769d6e63f（137823 字节 / 37 条目；单次 `python3 zipfile` 构建，终包自检全过后未再改动） |
| 平台 bundle_sha256 | 8031bed42fdddb670911dcff5e1788251cf0d5055a3efffe8a841f3769d6e63f（与本地一致） |
| 窗口配额 | limit=5、used=5、refused=false（本期额度用满） |
| native_trace | 165 条 conversation-record（role system/user/assistant/tool，时间升序），52608 字节；令牌值脱敏、超长正文截断带标记；包内 `native_trace/native_trace.jsonl` 与其逐字节相同 |
| 提交时间 | 2026-12-08T03:22:49Z（北京时间 11:22:49） |
| 出分时间 | 2026-12-08T04:19:03Z（北京时间 12:19:03），提交后约 56 分钟 |
| 查询命令 | `playground status --attempt-id 150363 --json` |

## 第一步：题面运行契约核对（逐条抄录）

1. **五个维度与分值**：实际效果 40（任务完成度 15 / 结果正确性 15 / 结果完整性 5 / 结果可核验性 5）、使用增益 25（质量增益 15 / 效率增益 5 / 增益可验证性 5）、创新增益 15（新增能力 5 / 方法改进 5 / 创新证据 5）、可靠体验 10（调用与易用性 3 / 运行稳定性 4 / 异常处理 3）、生态贡献 10（文档完整性 3 / 资源可复用性 4 / 分享推广价值 3），GitHub 附加分 5。核对结果：与题面一致。
2. **Harbor 段**：提交落点 `/app/submission/SKILL.md`；输入 `/input/case.json` 与 `task.md`；工作目录 `/app/work`；输出 `/app/output` 且 `result.json` 含 `output_contract` 全部字段与 `case_id`；预算 64 请求 / 900 秒 / 单次 16384 token；资源 ≤50 个 UTF-8 文本文件、单文件 500KB、合计 2MB、无符号链接。核对结果：原文仍在，未变。
3. **workorder 句**：仍含 `actual9document`、`aliases`、`administrative version notes`、`metadata`、`searches/questions`、`recovery/index`。核对结果：一致。
4. **交付要求**：仍含「请在提交包根目录放置一个 `SUBMISSION.md`」，并要求写好任务／好作品／好效果三块。核对结果：一致；本份 P0 已进包。

## 16 个未改文件 hash-object（与 v1.0.0-初版 逐字节一致）

| 相对路径 | git hash-object |
| --- | --- |
| config/field_dictionary.json | fbaee992bec835c47527a431b5e1406948f9c1f0 |
| examples/minimal_example.md | 9cff235e14d73ad9876214d7504ac7bfa77d8f40 |
| references/edge_cases.md | 4af951f554a05d0ca6b69c6fdf6e7e2f18d1193d |
| references/output_contract.md | 83b56835db5d89e00c6b78d4c81a009cc5dd9ae6 |
| references/provenance_model.md | b28f18306253b925da159ee19a4657449c89289b |
| references/reproduce.md | 91a405a3676a5ea9e3ea605a5b4756d9c9fb1f25 |
| schemas/provenance.schema.json | 456d2d359e0752eeddcc25b672bbaded93c4b93e |
| schemas/result.schema.json | a02cda57b0b5bb4446528c2933e764b1af95be90 |
| scripts/adjudicate.py | 246efeef86b19bdf01eac4a3e2f5c0be80bf1426 |
| scripts/build_manifest.py | b68cebfafa716e8aa6665c0b08a555df000ba52a |
| scripts/extract_from_content.py | 9b7e7444db15be02473a6a8c5c207cd00eec8ec5 |
| scripts/extract_from_filename.py | 252d4f95d72399ac4c7139af46dc6817a16e247d |
| scripts/ledger_common.py | eee5d74fdad69813944a130e1abea519984a3c61 |
| scripts/preflight_check.py | 4b5a3defcfd4c4fab3b2ac173f127941b401a70b |
| scripts/qa_cite.py | 418e6a49095c00e5146393522ac67716d665a2f1 |
| scripts/recover.py | b46d48ff0d2a0eb53a72515786e06f96a85a7b0e |

## 6 改 2 新的 diff 摘要

| 文件 | 类型 | diff | 说明 |
| --- | --- | --- | --- |
| SKILL.md | 追加 | +7/-0 | 末尾追加「⑤ 证据导出与基线对照（v1.3.0 自动）」；frontmatter 与 ①–④ 节逐字节不变 |
| README.md | 追加 | +14/-0 | 末尾追加 §9（P1–P5 与守成说明） |
| scripts/parse_admin_notes.py | 修改 | +42/-9 | P2 备注作用域（剥提示词 → 唯一同主干文件 → 追加 file 级候选，保留 `*`） |
| scripts/join_companion.py | 修改 | +156/-0 | P1 `--alias-pass`（闭包 ≤4、只处理未匹配行、ambiguous 不猜、写 alias_bridge） |
| scripts/finalize.py | 修改 | +53/-6 | P3 归一化键 + 同义词表；产物不存在仍 null |
| scripts/provenance_pipeline.py | 修改 | +23/-2 | `run_step` 增 timeout；P1 pass 插在 parse 之后；P4/P5 在 finalize 之前 |
| scripts/export_evidence.py | 新增 | 10112 B | P4 证据投影（index/conflicts/permissions/skipped/change_log/summary） |
| scripts/baseline_compare.py | 新增 | 10799 B | P5 同输入朴素基线 + comparison.json/md |

## 12 组夹具对照（详见 `parity_report.md`）

| 夹具 | 父版 rc | 新版 rc | 六件主产物 | 结论 |
| --- | --- | --- | --- | --- |
| f1 9 文档 + 伴随表 + 检索 3 问 + 恢复 2 条 | 0/0 | 0/0 | IDENTICAL | 仅新增 P4/P5 产物 |
| f2 别名链（旧→中→新，伴随表用最旧名） | 0/0 | 0/0 | DIFF（预期） | P1 命中，project/year 归位 |
| f3 别名歧义（一旧名对两文件） | 0/0 | 0/0 | IDENTICAL | P1 判 ambiguous，不产候选 |
| f4 备注点名（报告A-备注.md → 报告A.pdf） | 0/0 | 0/0 | DIFF（预期） | P2 产出 file 级 0.95 候选 |
| f5 全库级备注（无同主干文档） | 0/0 | 0/0 | IDENTICAL | 与父版逐字节一致 |
| f6 契约含 index_path/conflicts/log | 0/0 | 0/0 | IDENTICAL | P3 填真实路径，六件主产物不变 |
| f7 契约键全已知 | 0/0 | 0/0 | IDENTICAL | result.json 与父版一致 |
| f8 GBK 伴随表 + 幽灵行 | 0/0 | 0/0 | IDENTICAL | companion_unmatched 计数一致 |
| f9 深层目录 + 中文/特殊字符名 | 0/0 | 0/0 | IDENTICAL | 逐字节一致 |
| f10 内容相同副本 + 同名覆盖风险 | 0/0 | 0/0 | IDENTICAL | dup 组一致，`__N` 不覆盖 |
| f11 坏 zip + 空目录 + 无权限 | 0/0 | 0/0 | IDENTICAL | skipped/permissions 多出条目 |
| f12 无 case.json | 0/0 | 0/0 | IDENTICAL | 两版 rc=0，result 结构相同 |

无「父版相同、新版不同且不在允许清单内」的组；f2/f4 的差异已逐槽核对（见 parity_report）。

## 第六步 A–J 闸门（演示案例 f1 同构，全 PASS）

| 闸门 | 结果 |
| --- | --- |
| A 静态 | `py_compile scripts/*.py` 退出码 0；`preflight_check.py --output /tmp/library-preflight.json` 退出码 0（24 文件 / 176720B / 7 gate 全 OK）；报告不进版本目录 |
| B 运行 | 两条命令退出码 0；`pipeline_steps.json` `all_ok=true`；11 个子步骤 rc 全 0；无 traceback |
| C 结果 | `status=complete`；`case_id` 与 case.json 相等；output_contract 每键非 null |
| D 落库 | library 11 = 可读非 harness 文档 10 + 恢复 1；逐文件 sha256 = 源；目录层级 = 裁决 project/year |
| E 台账 | 每个已填字段在 provenance 有 source/evidence；duplicates 只按 sha256 成组、keep 最短；version 边 evidence 非空 |
| F 检索恢复 | 命中带 file/line/snippet；无命中 no_evidence 并写缺什么；recovery 有 action 与 expected/actual sha256 |
| G 新产物 | index/conflicts/permissions/skipped/change_log/summary/comparison.json/comparison.md 均存在且可解析 |
| H 规模 | 输出 29 个 UTF-8 文本文件；单文件最大 70805B；合计 145908B；无符号链接 |
| I 洁净 | 无令牌值、无 `__pycache__`/`*.pyc`、无 PLACEHOLDER；BOM/CRLF 仅出现在基线既有 `manifest.csv`（utf-8-sig + CSV CRLF，为兼容表格软件且与父版逐字节一致） |
| J 幂等 | 同一案例全新 work/output 再跑一次，六件主产物 sha256 与首次一致（P4/P5 产物的 generated_at 为时间戳） |

## 出分后处置（本会话只记录）

本期 5 次额度已用满，不再提交任何字节。出分后只回填终分/判词/status 并刷新榜单，不改版本内容、不改包、不删除 attempt。

<!-- platform-verbatim attempt=150363 -->
```text
status=scored
score=68.3333
resultsJson.harbor_status=scored
resultsJson.harbor_reward=0.68333333
scoringState.scoreIsFinal=true
scoringState.state=final
scoringDetails.gradable=true
scoringDetails.trace_factor=1
scoringDetails.source=harbor_worker
scoringDetails.summary=Received and graded in full. Solid — refine for a more complete and rigorous solution.
execLog=null
createdAt=2026-12-08T03:22:49+00:00
updatedAt=2026-12-08T04:19:03+00:00
```
