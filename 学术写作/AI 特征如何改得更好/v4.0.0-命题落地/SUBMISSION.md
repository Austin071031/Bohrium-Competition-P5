# v4.0.0-命题落地 — AI 特征如何改得更好

- 赛道：学术写作
- 题目：AI 特征如何改得更好
- 挑战 ID：`ai-e194e609`
- 方向：命题落地（抽象表态落到同一编号段已有的具体命题）
- 父版本：`v2.0.0-增益补齐`（attempt 162669，终分 56.3333）
- Attempt ID：174074

| 项 | 值 |
| --- | --- |
| Attempt ID | 174074 |
| 状态 | 待出分（`submitted`，`scoreIsFinal: false`，`state: queued`） |
| 得分 | 未出分（返回里的 `score: 0` 是排队占位） |
| 提交时间（北京时间） | 2026-12-21 15:01 |
| 查询时间（北京时间） | 2026-12-21 15:01 |
| 查询命令 | `playground status --attempt-id 174074 --json` |
| 提交命令 | `playground submit --challenge-id ai-e194e609 --bundle bundle-clean.zip --raw-messages trace.jsonl --model grok-4.7 --harness cursor-agent` |
| 包 | `bundle_sha256: c6c3d36a95de28982b96a79eb11a34160d09bed4198977a3fbd17603dfe97b36` |

# SUBMISSION — proposition-land

## 好任务

适用对象是编辑已经用 `E01`…`E0n` 和黄色高亮圈定的科研段落。典型输入是一份 Word，或带 `[[ ]]` 的 Markdown，外加 `case.json`。期望产出是每段可直接粘贴的替换稿，以及一张保真核对表：原句、改句、动作、数字、引文和研究状态。

不处理未编号段落，不按批注改写，不补写原稿没有的事实、数字或引文，也不把计划、构造示例或解释写成已完成研究。已经把路线、计划或发现写清楚的段落保留原句。

值得做，是因为题面要的是成稿，不是只删套话。先前几版要么先改写再过护栏，要么只允许搬动原句。这一份把抽象表态落到同一段已经写出的具体命题。

## 好作品

| 文件 | 分工 |
| --- | --- |
| `SKILL.md` | 入口：只跑 `scripts/land.py` |
| `scripts/land.py` | 读稿、落地、保真回退、写 `result.json` |
| `scripts/selftest.py` | 合成示例、缺稿、最小 docx 黄标锁定 |
| `references/landing-rules.md` | 九条落地规则 |
| `examples/synthetic/` | 合成示例，不是官方案例 |

Harbor 入口是 `/app/submission/SKILL.md`，挂载后跑 `python3 /skills/weekly-skill/scripts/land.py`。

## 好效果

本地验证只用了合成示例和仓库里已有的 C01–C03 复现稿。公开下载包没有官方 Word，这些复现稿不是官方案例，也不进提交包。

- `python3 scripts/selftest.py` 打印 `PASS all`，退出码 0。
- 合成例 `SYNTHETIC-LAND-01`：E01 保留 `2.0` 和 `has not`；E02 去掉广泛关注并留下 `12 台`；E03 压成「本文提出了一种检测架构。」；E04 去掉重复引导语并留下「尚未开展」；E05 去掉拔高并留下「不构成定型结论」。
- 缺稿时仍写出 `result.json`，`status` 以「失败」开头。
- 最小 docx：锁定尾句 `LOCKED-TAIL.` 保留，批注只记录。

C01–C03 复现稿上，父版本 `v2.0.0-增益补齐` 与本版都退出码 0。父版本只交出带高亮的目标，状态为「部分完成」。本版交出 E01–E08，状态为「成功」。高亮目标上的替换稿对比：

| 案例 | 目标 | 父版本 replacement | 本版 replacement |
| --- | --- | --- | --- |
| C01 | E01 | 在当今新能源装备智能化快速发展的背景下，风电叶片结构健康监测受到了研究者的广泛关注。 | E01 本报告基于某风电场 2023 年的运行台账编制。 |
| C01 | E03 | 本文提出了一种创新的、系统的、全面的检测架构，具有重要的理论意义和工程应用价值。 | E03 本文提出了一种检测架构。 |
| C01 | E08 | 本研究无疑充分证明了该检测系统的普遍适用性，为风电运维提供了根本遵循。 | E08 需要说明的是，本报告仅为可行性评估，不构成系统定型结论。 |
| C02 | E03 | 结果表明，大粒种子的幼苗出现率显著高于小粒种子（P = 0.003），这可能是因为大粒种子贮藏了更多养分。 | E03 大粒种子的幼苗出现率显著高于小粒种子（P = 0.003），这可能是因为大粒种子贮藏了更多养分。 |
| C02 | E04 | 结果表明，大粒种子的幼苗出现率显著高于小粒种子（P = 0.003），说明大粒种子在森林更新中具有决定性优势。 | E04 大粒种子的幼苗出现率显著高于小粒种子（P = 0.003）。 |
| C02 | E08 | 本研究无疑具有开创性，全面揭示了种子质量与森林更新的普遍规律，可以推广到所有温带森林生态系统。 | E08 本研究讨论了种子质量与森林更新的关系。 |
| C03 | E04 | The results clearly demonstrate that code-switching is caused by students' insufficient English proficiency, which proves the deficit hypothesis. | E04 Excerpt (1) shows one instance: |
| C03 | E07 | To illustrate the coding scheme, consider the following constructed example: "S7: the eigenvalue — 特征值 — is negative." | E07 保留 constructed example，并带上同段「not drawn from the corpus」。 |
| C03 | E08 | This study undoubtedly provides a comprehensive and definitive account of code-switching in all English-medium STEM classrooms, and its findings can be generalized to every disciplinary context. | E08 This study provides an account of code-switching in English-medium STEM classrooms. |

这些对照不是平台分数。封闭词表以外的表态句仍会保留。
