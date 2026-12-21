# 起草中的冗余防御性表达预防 · v2.0.0-预防闸门

- 赛道：学术写作
- 挑战 ID：`challenge-b54a152b`
- 题目链接：https://play.bohrium.com/challenge/challenge-b54a152b
- 方向：承接 v1.0.0-预防闸门（attempt 162839，73.6667）的下游不变量闸门方向继续提分
- 版本说明：`CHANGELOG.md`；公开链接：`GITHUB_URL.txt`
- Attempt ID：164275

| 项 | 值 |
| --- | --- |
| Attempt ID | 164275 |
| 挑战 ID | challenge-b54a152b |
| 方向 | 下游预防闸门扩到 F1–F7（预防闸门 v2.0.0） |
| 父版本 | v1.0.0-预防闸门（attempt 162839，73.6667） |
| 状态 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`，`scoringState.state: final`） |
| 得分 | 71.3333（已出分） |
| 提交时间（北京时间） | 2026-12-15 17:26 |
| 查询命令 | `playground status --attempt-id 164275 --json` |
| 最近查询（北京时间） | 2026-12-21 16:10 |

<!-- platform-verbatim attempt=164275 -->
`playground status --attempt-id 164275 --json`（2026-12-16 14:04 北京时间）

- status：scored；score：71.3333
- resultsJson.harbor_status：scored；resultsJson.harbor_score：71.333333；resultsJson.harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final；scoringState.zeroReason：null
- scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- execLog：无
- 查询命令：`playground status --attempt-id 164275 --json`
<!-- /platform-verbatim attempt=164275 -->

## 好任务

**面向什么**：学术论文讨论起草中「把未核实问题写成研究缺陷、加入材料不支持的退让、丢失设计边界/阴性结果、把有条件的结论写成绝对」四类伤害，以及由此连带的数字编造、极性反转与任务要点漏写。

**适用对象与场景**：Agent 在 `/input` 拿到研究记录（`evidence.json` / `evidence.md`）、来源状态明确的提纲（`outline.md`，可为表格、标题分组列表、JSON 或带前缀行）和写明文体与字数目标的任务（`case.json` / `input.json` 的 `task` 字段或 `task.md`），要交一版自然讨论正文。

**典型输入**：`case.json`、`task.md`、研究记录与提纲；`--audit <已有正文>` 可只审并修复任意第三方初稿。

**期望产出**：`/app/output/discussion.md`（自然正文，不包 JSON、不另附来源表或自评表）、`prevention_report.json`（`passed`、`findings`、`counts`）、`result.json`（`case_id` 与 `output_contract` 全部字段，`status` 诚实为 `complete` / `partial` / `failed`）。

**明确不处理**：不判断材料本身真假、不联网补证；不改写文风或换近义词；不在正文后加表。

**为什么值得做**：题面伤害有三类且都可判定——把开放问题说成缺陷、加材料无支撑的退让、把记录里带条件的主张说成绝对；再加上官方 C01–C03 明确点名的 R2 要点（设计、点估计、区间、机制、放大验证范围、阴性结果、功效范围、非随机边界、后续）与 R4 字数/正文可用性，全部是可以机械核对的 F1–F7 七条不变量。做成下游闸门后，同一份材料上的任何初稿都能被逐条复核并就地修复，每条发现都带材料定位。

## 好作品

| 文件 | 分工 |
| --- | --- |
| `SKILL.md` | 入口与运行契约（`/input`、`/app/work`、`/app/output`，`result.json` 字段，`partial` 规则） |
| `scripts/run.py` | 多源读题（`case.task` + `task.md` + `task-instruction.txt`）、识别字数范围、解析表格/列表/JSON 提纲、路由五类状态、起草、调闸门、写 `discussion.md` 与 `result.json` |
| `scripts/guard.py` | F1–F7 纯审计/修复函数、`covered()` 覆盖判定、`passed()` |
| `scripts/selfcheck.py` | 14 项断言自检（正向合成示例 + F1–F7 植入缺陷反断言 + 英文/缺输入/表格/Audit 模式） |
| `references/prevention-guards.md` | 七条不变量定义、误报边界与修复规则 |
| `examples/synthetic/` | 中文合成示例 `SYN-DW01-01`（350—500 字，表格提纲 + `evidence.json` + `evidence.md`，非官方固定案例） |

**主要步骤与判断规则**：

1. **读题**：从 `case.json`/`input.json` 的 `task`、`task.md`、`task-instruction.txt` 汇总任务；提取 `350—500字`、`to N words`、`between A and B words`、`不超过 N 字` 等范围。官方 C01–C03 的字数写在 `input.json.task`（v1.0.0 会漏）。
2. **解析提纲**：`case.outline` → 提纲 Markdown 表格（识别编号/状态/内容列）→ 标题分组列表（标题状态向下继承）→ `evidence.json`（`source_status`/`status`/嵌套键）→ 带前缀记录行；按归一文本去重。
3. **路由**：声明状态优先；未声明问句归 `unverified`；记录原文命中或高 token 重合归 `fact`。
4. **起草**：事实段、边界+阴性段、开放问题段、后续段；不足下限时只用材料里尚未覆盖且带数字的新记录行，去掉英文前缀并用 `具体而言，`/`材料还记录，` 等交替衔接，不堆参数。
5. **闸门（F1–F7）**：
   - F1 缺陷膨胀：待核实项写成带缺陷动词的陈述 → 改回开放问题；
   - F2 无支撑退让：退让短语在正文不在任何材料 → 删分句；
   - F3 边界丢失：设计边界/阴性结果缺失（阴性需阴性极性才算覆盖）→ 从材料补回；
   - F4 力度膨胀：记录带 `may`/`可能`/条件的主张被说成 `证明`/`导致`/`显著高于` → 恢复记录原句；
   - F5 数字编造：正文数值 token 不在材料 → 删句；
   - F6 极性反转：阴性结果被改成正向显著 → 恢复阴性原句；
   - F7 必需覆盖缺失：任务点名且材料具备的要点（比较/设计/估计/区间/机制/放大范围/阴性/功效/边界/后续）正文未覆盖 → 从记录补原句，否则保留未修复。
6. **判定**：`passed` 仅当全部发现项已修复；任何未修复项、字数越界、正文含表格、缺材料都写入 `limits`/`uncertainty` 并降为 `partial`，不掩盖。

**复用**：换一份 `case.json` 与材料目录即可，不改代码；中英文自动判定；`--audit` 复核已有初稿。

## 好效果

**实际做过的验证**（本地实跑，非官方评测分数）：

- 合成示例 `examples/synthetic/`（`SYN-DW01-01`，350—500 字任务，表格提纲 8 行 + `evidence.json` + `evidence.md`）：`python3 scripts/run.py` 退出码 0，`discussion.md` 376 字，在 350—500 内，`prevention_report.passed=true`，`counts` 全 0，`result.json.status="complete"`；正文四段连续，待核实项「两厂的补料流速是否存在差异？」保持问句，无表格、无来源/自评表。
- `python3 scripts/selfcheck.py` → **PASS 14/14，退出码 0**。关键是反向断言（证明闸门真的会拒绝并修复，不只是点头）：
  - 植入「两厂的补料流速未被控制，这是一处设计缺陷。」→ 报 **F1** 并改回开放问题；
  - 植入「由于样本量较小，结果可能受多种因素影响，仍有待进一步研究。」→ 报 **F2** 并全部删除；
  - 删掉全部阴性结果表述 → 报 **F3** 并从材料补回「未达到显著（p = 0.31）」；
  - 把「可能部分与…溶氧水平有关」改成「证明…导致了这一差异」→ 报 **F4** 并恢复「可能」；
  - 植入「55.8 g/L」→ 报 **F5** 并删句；
  - 把阴性结果改成正向显著 → 报 **F6** 并恢复阴性原句；
  - 任务要求机制/边界/阴性而正文只写一条估计 → 报 **F7**；
  - `--audit` 外部缺陷初稿被修复且写出 `result.json`；表格检测、`case.task` 范围提取（350—500 / between 90 and 400 words）、`evidence.json` 状态解析、英文示例、缺 `case.json` 诚实降级（`case_id="unknown"`、`status=partial/failed`）均通过。
- 修掉的真实问题：表格解析把「编号」列混进正文；`evidence.json` 键值行被当成补字句；阴性结果被同主题普通句误判为已覆盖；`依据 task 字段提取范围` 在合成示例上漏检（已改为 `case.task` + 任务文本多源）；`F1` 缺陷词表漏掉「未被控制」「设计缺陷」。

**仍会失败或有限制**：

- 只检措辞/结构不变量，不检事实真假。
- F1 依赖与待核实项的 topic token 重叠，完全不沾边的改写缺陷会漏检。
- F2 为显式短语清单（见 `guard.CAVEAT_PHRASES`），清单外空退让不抓——有意保持窄以避免误删必要限定。
- 字数不足时只能从材料已有数字行补足，材料可用行不足时如实 `partial`。
- `examples/synthetic/` 是合成示例，不是官方 C01–C03 答案，也未在官方 Harness 上跑过，不报分数预期。
