# v1.1.1-别名与约定目录重包 提交记录

| 项目 | 内容 |
| --- | --- |
| 挑战 ID | challenge-2bfd9194 |
| 赛道 | 资料管理 |
| 题目 | 科研资料库与文件管理 |
| Attempt ID | 149386 |
| 状态 | 已出分 |
| 得分 | 0 |
| 方向 | v1.1.0 字节钉死重包 + 终包自检铁律 |
| 父版本 | 145575（v1.1.0-别名与约定目录，终分 0） |
| 父版链 | 145575 ← 138898（v1.0.0-初版 = 第四期 108118，v2.2.0-元数据正确性强化，终分 68.6667） |
| 源提交 | b84a2045ff0df6b8bb62feae78fc7c929c6e5890（Academic-Document-Management，科研资料库与文件管理/v2.2.0-元数据正确性强化） |
| 技能来源 | 期次仓库 `资料管理/科研资料库与文件管理/v1.1.0-别名与约定目录` 的 22 个技能文件，逐字节复制 |
| 22 文件核对 | 复制前后各跑一次 `git hash-object`，22/22 与来源清单一致（下表） |
| 本地检查 | `python3 -m py_compile scripts/*.py` 退出码 0；`python3 scripts/preflight_check.py --output /tmp/library-preflight.json` 退出码 0（22 文件 / 159627B / 7 gate 全 OK） |
| 夹具与幂等 | 八组夹具（f1–f8），每组两次干净运行，两命令退出码均 0，归一化产物树摘要一致（下表） |
| 200 文件规模 | 管线 1.145 / 1.148 / 1.181 秒（三次）；容器整轮 wall 1.34–1.55 秒，远低于 300 秒上限 |
| 最终 zip sha256 | 7a0d457869d439e4982dd689b76d51f19579a8c8e7b116c80334fe6232a62e9b（171698 字节 / 34 条目；单次 `python3 zipfile` 构建，终包自检全过后未再改动） |
| 平台 bundle_sha256 | 7a0d457869d439e4982dd689b76d51f19579a8c8e7b116c80334fe6232a62e9b（与本地一致）；平台记录 bundle 171698 字节 / 34 条目 |
| native_trace | 312 条 conversation-record（role system/user/assistant/tool，时间升序），98484 字节；令牌值脱敏、超长正文截断带标记（沿用本仓库既有约定），事件/角色/时间戳全部保留；包内 `native_trace/native_trace.jsonl` 与其逐字节相同 |
| native_trace sha256 | 1788bc7b03e375c5d3fcc0696437e9c288a6b5ba05a0af3afc009d535098e26b（本地 == 平台记录） |
| 提交时间 | 2026-12-07T03:47:35Z（北京时间 11:47:35） |
| 窗口配额 | limit=5、used=3、refused=false；窗口 2026-12-02T13:00:00Z – 2026-12-31T16:00:00Z（Asia/Shanghai） |
| 查询命令 | `playground status --attempt-id 149386 --json` |

## 22 个技能文件 hash-object 核对（复制前 = 复制后）

| 相对路径 | git hash-object |
| --- | --- |
| SKILL.md | 8b866a7198e561a2efbf751889aa8a50ab771b0b |
| README.md | 86f3e3d37a2ac2e0c5fd9ceb3db3cd36a7132dc6 |
| config/field_dictionary.json | fbaee992bec835c47527a431b5e1406948f9c1f0 |
| examples/minimal_example.md | 9cff235e14d73ad9876214d7504ac7bfa77d8f40 |
| references/edge_cases.md | 5b712975953719e5eca8c05cabaafc0363da7544 |
| references/output_contract.md | 83b56835db5d89e00c6b78d4c81a009cc5dd9ae6 |
| references/provenance_model.md | b28f18306253b925da159ee19a4657449c89289b |
| references/reproduce.md | 91a405a3676a5ea9e3ea605a5b4756d9c9fb1f25 |
| schemas/provenance.schema.json | 456d2d359e0752eeddcc25b672bbaded93c4b93e |
| schemas/result.schema.json | a02cda57b0b5bb4446528c2933e764b1af95be90 |
| scripts/adjudicate.py | 246efeef86b19bdf01eac4a3e2f5c0be80bf1426 |
| scripts/build_manifest.py | f3851d51d87f6b41d7e1f928da0ee5025a222c59 |
| scripts/extract_from_content.py | 9b7e7444db15be02473a6a8c5c207cd00eec8ec5 |
| scripts/extract_from_filename.py | 252d4f95d72399ac4c7139af46dc6817a16e247d |
| scripts/finalize.py | 9c442d673a275de2d061cfc11c911a376b816243 |
| scripts/join_companion.py | 6446eaad97f56f62f2c9c4e8e32f02a38d9a4eb8 |
| scripts/ledger_common.py | a011ddb3976d4d803568a121f6e2ca7a410ed073 |
| scripts/parse_admin_notes.py | 2dcb349ddea8a0863ca063a32e64a469bb2c485f |
| scripts/preflight_check.py | 4b5a3defcfd4c4fab3b2ac173f127941b401a70b |
| scripts/provenance_pipeline.py | 16fe045b49f7fa44b6f30e265b921af37a24fc9a |
| scripts/qa_cite.py | 418e6a49095c00e5146393522ac67716d665a2f1 |
| scripts/recover.py | 72f39c5c449fa9adb3e897f035214af07e2021ba |

## 评测原姿势夹具（POSIX Linux 容器；合成示例，不进包/不进仓库）

两条命令逐字执行：`finalize.py ... --partial` 然后 `provenance_pipeline.py ...`。命令内路径为 `/skills/weekly-skill`、`/input`、`/app/work`、`/app/output`。

| 夹具 | RC1/RC2 | 关键槽值（两次干净运行一致） |
| --- | --- | --- |
| f1 失败夹具：别名 + 点名备注 + 模板 | 0 / 0 | recovery `action=restored`、`matched_by=alias`、`sha256_expected==sha256_actual`（314344a2…9233ee）；说明.txt title 是其自身首行，非「热稳定性」；`旧稿.txt` 不在 `companion_unmatched.jsonl`；新稿.txt `library_path=library/Alpha/2024/实验记录/新稿.txt`；检索「样品温度」`answered`，命中 `library/Alpha/2024/实验记录/新稿.txt` 第 1 行带 snippet |
| f2 守成夹具（同字节材料，备注仅 `year: 2020`，无 layout/recovery，task.md 无模板行） | 0 / 0 | 与 v1.0.0-初版同姿势对照：library_path 逐项一致、库级 year 值一致、duplicates 分组一致、全部 fields 与 versions.json 一致；唯一差异是 result.json.change_records 的步骤顺序（v1.1.0 有意把 parse_admin_notes 前移） |
| f3 模板反例（task.md 两行模板） | 0 / 0 | 走默认路径 `library/Beta/2021/甲稿.txt`；result.json.uncertainty 含 `template_not_adopted` |
| f4 字典形态恢复 | 0 / 0 | `新稿.txt` → restored；`缺这个.pdf` → not_found（不崩溃） |
| f5a 字典形态检索（searches 字典 + questions 无命中） | 0 / 0 | `样品温度` → answered（file/line/snippet）；`不存在的关键词zzz` → no_evidence |
| f5b 字典形态问答（questions 命中 + searches 无命中） | 0 / 0 | `样品温度是多少？` → answered（file/line/snippet）；`不存在的关键词zzz` → no_evidence |
| f6 材料在压缩包内（好 zip + 截断坏 zip） | 0 / 0 | `内部旧名.txt` → restored，sha256 一致，`matched_source=资料.zip::包内资料.txt`，扫描账本 origin 为 `zip:资料.zip`；坏 zip 登记为非 ok，不崩溃 |
| f7 GBK 编码备注 | 0 / 0 | 甲稿.txt `title=甲稿标题`、`year=2019`（admin_note）；乙稿.txt 未被涂（title≠甲稿标题、year≠2019）；2 条 admin_note 候选；内容嗅探候选 evidence 记 `text decoded as gb18030`（备注点名行的 admin_note evidence 原样引述行号与原文，不含编码串） |
| f8 规模与预算（200 个材料文件：深层目录/中文名/40 重复/20 两版） | 0 / 0 | 扫描条目 ≥200、落库可读 ≥200、duplicate 组 39、version 链 ≥20、`status=complete` |

幂等：以上每组各做两次**干净运行**（清空 work/output），归一化产物树（JSON 去时间戳、JSONL 去时间戳后排序、点文件哈希）摘要逐组相同。

## 打包与提交协议（铁律）

1. outputs 只放 22 个技能文件，SKILL.md 在根且唯一；单次构建 dry-run，解包后**只删 `results/` 与 `logs/`**（CLI 生成的 `traces/trace.jsonl` 与 `traces/raw_messages.jsonl` 必须保留——`playground submit --bundle` 的格式闸门要求 `traces/trace.jsonl` 存在，另有 `arm_manifest.json` 与恰好一个 `native_trace/` 文件）；再修正 `src/reproduce.py`（22 个 hash 逐个核对）、`characterization.json`、Dockerfile/requirements.txt/README.md，放入 `native_trace/native_trace.jsonl`（与 `--raw-messages` 逐字节相同），用 `python3 zipfile` 单次打出 `final.zip`。
2. **终包自检对着 `final.zip` 本身**：解到全新临时目录，核对 22 个 outputs blob 哈希、SKILL.md 根上唯一、无 `__pycache__`/`*.pyc`、无 BOM/CRLF、JSON 可解析、脚本可 py_compile、无符号链接、native_trace 恰一份且与轨迹逐字节一致、无占位与合成轨迹残留、不含器皿夹具与报告文件、outputs 22 文件且 zip ≤200KB、包内 grep 不到 `asp_`/`ghp_`。
3. 自检后算 `final.zip` sha256 并写入本文件；此后改动任何字节（含轨迹）都作废该 zip，回到打包第 2 步。正式提交只跑一次，核对平台 `bundle_sha256` 与本地一致。

---

本份与 145575 的技能内容逐字节相同；唯一变化是打包协议——自检对着最终 zip 本身，自检后任何改动作废重打；若本份出分正常则坐实 145575 的 0 分来自打包事故。

<!-- platform-verbatim attempt=149386 -->
```json
{
  "id": 149386,
  "status": "scored",
  "score": 0,
  "execLog": null,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0,
    "harbor_score": 0,
    "harbor_status": "scored",
    "score_percent": 0,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0,
    "playground_score": 0,
    "source": "harbor_worker",
    "summary": "Received and graded in full. The grader did not find a complete, genuinely-derived solution — have your agent work the problem through and verify its result before resubmitting.",
    "total_score": 0,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 0,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "createdAt": "2026-12-07T03:47:35+00:00",
  "updatedAt": "2026-12-07T04:21:02+00:00",
  "bundlePath": null
}
```
<!-- /platform-verbatim -->

## 出分与归因

- 提交 2026-12-07T03:47:35Z，出分 2026-12-07T04:21:02Z（北京时间 12-07 11:47:35 提交、12:21:02 出分，约 33 分钟）。
- 查询命令：`playground status --attempt-id 149386 --json`（2026-12-07 21:58 北京时间）。
- 判词与 145575 完全相同（not a complete, genuinely-derived solution），`gradable=true`、`trace_factor=1`、`execLog=null`。
- 结论：字节钉死的重包（本地 zip sha256 7a0d4578…，包内 22 个文件 hash 全对）得到与 145575 相同的 0 分。上一份的「打包事故」假设因此被否定——问题不在打包，而在 v1.1.0 那套技能内容在评测运行时下的行为。v1.0.0-初版（138898）在同类判词下得 68.6667，两者唯一差异就是 v1.1.0 改动的六个脚本与两份文档。
