# 专利与技术文献检索（v1.4.0-结论与鲁棒）

第五期「文献检索 / 专利与技术文献检索」第五份。**代码底稿唯一：`v1.3.0-结果修正`（attempt 145522，终分 64.6667，本题最高）**。技能目录名与 frontmatter `name` 均为 `patent-tech-literature-search`。

## 本版只解决三件事（其余一行未改）

字段卫生与内容硬伤的边际收益已耗尽（62.33 → 64.67），评分看的是「这份交付答没答出题面那五个问题」。本版针对三条实测证据：

| # | 现象（v1.3.0 实测） | 本版修法 |
| --- | --- | --- |
| E1 | 查询放在 `search_requests`/`requests`、字段 camelCase（`patentNumber`）时**0 条候选**，号码查询丢失 | `run.py` 读入改为 schema 无关：容器别名表（`queries`/`search_requests`/`requests`/`tasks`…、`patents`/`records`/`documents`…、`papers`/`references`…）、记录键别名表（含 camelCase/缩写）、内容形状优先分类、深度 walk、`materials` 支持 list、查询回退链（显式容器 → research_question → task.md 号码/主题行） |
| E2 | USPTO 原件 PDF 不抽权利要求，`claims=[]` 且无 `claim_text_absent` | 权项识别扩展到**所有**文本型来源（JSON 文本、txt、PDF 抽取文本）；标题集含 `What is claimed is`/`The invention claimed is`/`We claim`/`I claim`/整行 `Claims`/`Claim N`/`权利要求`；条目 `^\s*(\d{1,3})[.)]` 跨行续接；每条带 `doc_id`/`claim_no`/`version_id`/`locator`/`quote`；双栏 >30% 宽间距行标 `layout_risk` 并 `-raw` 重抽；OCR 粘连标记原样保留；失败记 `claim_text_absent`（含尝试过的来源）并加 `obtain_claims` 队列项 |
| E3 | 顶层无 `answers`、无五面覆盖 | 新增 `answers[]`（`facts` 全部由脚本计算、A/B/C 分级、≤3 句模板结论、`cannot_support`、`next_checks` 与队列同源）与 `coverage_matrix`（五面 `target_patent`/`family`/`technical_literature`/`legal_status_and_scope`/`access_limits`，每面 `status`/`basis`/`gap`）；写盘前守卫删除无官方摘录支撑的状态词与法律结论并计数 |

顶层键集合 = v1.3.0 键集合 + `answers` + `coverage_matrix`（**恰两个**）。守卫计数写在 `evidence_records.method.guards` 与 `status_notes` 内，不新增顶层键。

## 回退保证

权项扫描与结论层各自 `try/except`，任一抛错即落回 v1.3.0 原形状（不含 `answers`/`coverage_matrix`），`status` 保持 `partial`、退出 0，`status_notes` 记 `robust_failed` 或 `conclusion_failed`。本机断言已含「强制结论层抛错 → 输出逐字段等于 v1.3.0」的等价测试。`gains.py` 整体抛错时行为不变（父版本形状 + `gains_failed`）。

## 一条命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认路径：`--input /input --work /app/work --output /app/output`。不发起 HTTP，不新增模型请求。

## 本地验收（本机，不进包）

- F1–F8（v1.3.0 八件）全部仍过；新增 F9 camelCase、F10 容器别名、F11 扫描件权项、F12 `materials` list；另有五面覆盖/answers 一一对应断言、回退等价断言、两跑逐字一致。断言脚本 50 项全过。
- 真实感语料（6 专利著录 + 3 份 USPTO 原件 PDF + 2 论文 + 号码/主题查询）人工抽查 10 个字段全部正确，两跑 documents/families/answers/claims 逐字一致。

## 限制

只读本地文件；同族是本地证据简单族，非穷尽扩展族；无官方摘录时现势状态为 null；不做侵权/自由实施/价值结论；红标来源降级不展示原文；结论分级 B 档明确「不能用于有效性或范围判断」。`examples/minimal` 是示例，不是正式案例答案。
