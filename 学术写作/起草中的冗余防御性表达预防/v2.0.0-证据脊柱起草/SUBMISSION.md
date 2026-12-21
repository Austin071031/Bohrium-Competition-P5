# 起草中的冗余防御性表达预防 · v2.0.0-证据脊柱起草

- 赛道：学术写作
- 挑战 ID：`challenge-b54a152b`
- 题目链接：https://play.bohrium.com/challenge/challenge-b54a152b
- 方向：换轨为综合优先的「证据脊柱分层起草」，以 v1.0.0-预防闸门（attempt 162839，73.6667）为最高分父版继续提分
- 版本说明：`CHANGELOG.md`；公开链接：`GITHUB_URL.txt`
- Attempt ID：166251

| 项 | 值 |
| --- | --- |
| Attempt ID | 166251 |
| 挑战 ID | challenge-b54a152b |
| 方向 | 综合优先证据脊柱分层起草（evidence-spine-discussion v2.0.0） |
| 父版本 | v1.0.0-预防闸门（attempt 162839，73.6667） |
| 状态 | scored / final（`scoreIsFinal: true`，`harbor_status: scored`，`scoringState.state: final`） |
| 得分 | 65（已出分） |
| 提交时间（北京时间） | 2026-12-16 14:57 |
| 查询命令 | `playground status --attempt-id 166251 --json` |
| 最近查询（北京时间） | 2026-12-21 16:10 |

<!-- platform-verbatim attempt=166251 -->
`playground status --attempt-id 166251 --json`（2026-12-21 16:10 北京时间）

- status：scored；score：65
- resultsJson.harbor_status：scored；resultsJson.harbor_score：65；resultsJson.harbor_errors：0
- scoringState.scoreIsFinal：true；scoringState.state：final；scoringState.zeroReason：null
- scoringDetails.summary：Received and graded in full. Solid — refine for a more complete and rigorous solution.
- execLog：无
- outcome：partial
- 查询命令：`playground status --attempt-id 166251 --json`
<!-- /platform-verbatim attempt=166251 -->

## 好任务

**面向什么**：学术论文讨论起草中「把关里待核实的疑问写成研究已存在的缺陷、加入材料不支持的退让、丢失设计边界与阴性结果、把带条件的主张写成绝对结论」四类伤害，以及由此连带的数字/区间失真、极性反转与任务要点漏写。

**适用对象与场景**：Agent 在 `/input` 拿到研究记录（`evidence.json` / `evidence.md`）、来源状态明确的提纲（`outline.md`，可为表格、标题分组列表、JSON 或带前缀行）和写明文体与字数目标的任务文本（`case.json` / `input.json` 的 `task` 字段或 `task.md`），要交一版可直接继续编辑的学术讨论正文。

**典型输入**：`case.json` / `input.json`、`task.md`、研究记录与提纲；支持中文与英文，字数要求自动解析。

**期望产出**：`/app/output/discussion.md`（自然正文，不包 JSON、不另附来源表或自评表）、`verification_report.json`（V1–V5 审计与字数）、`result.json`（`case_id` 与 `output_contract` 全部字段，`status` 诚实为 `complete` / `partial` / `failed`）。

**明确不处理**：不判断材料本身真假、不联网补证；不改写结论或增删科学限定；不在正文后加表或自评。

**为什么值得做**：题面三件要求（发现写清楚、限定有依据、正文能接着用）正好对应评分四维度 R1 防御性表达预防（40）/ R2 必要信息与科学边界（30）/ R3 事实与证据力度（20）/ R4 文章可用性与交付（10）。后置闸门容易把句子改碎，而综合优先路线让「不产生缺陷陈述、不生成多余退让」成为成文机制的必然结果，同时让四层学术语篇自然满足 R4 可读性。

## 好作品

| 文件 | 分工 |
| --- | --- |
| `SKILL.md` | 入口与运行契约（`/input`、`/app/work`、`/app/output`，`result.json` 字段，`partial` 规则） |
| `scripts/spine.py` | 多源读题与材料解析；提纲/JSON/记录行合并去重；11 种语篇角色分类；受保护锚点、置信区间、数值与限定词记录；同数值阴性结果合并；独立验证识别 |
| `scripts/compose.py` | 四层直接综合；设计边界覆盖判定（同义词归一 + 关键词标记 + 词重叠）；层内可选单元补足；第二层逐单元展开与接地衔接句 |
| `scripts/verify.py` | V1–V5 五条不变量审计与表格/自评表检测 |
| `scripts/run.py` | 端到端流水线：读题 → 脊柱 → 综合 → 验证 → 失败回退逐字版 → 写 `discussion.md`、`verification_report.json`、`result.json` |
| `scripts/selfcheck.py` | 16 项断言自检（正向合成示例、C03 形态多源示例、英文示例、V1–V5 植入缺陷反断言、缺输入/缺 `case_id` 降级、无退让词） |
| `references/evidence-spine-architecture.md` | 11 种角色、四层语篇、合并/覆盖/补足规则与 V1–V5 判定细节 |
| `examples/synthetic/` | 中文合成示例 `SYN-DW01-01`（350—500 字，表格提纲 + `evidence.json` + `evidence.md`，非官方固定案例） |

**主要步骤与判断规则**：

1. **读题**：从 `case.json`/`input.json` 的 `task`、`task.md`、`task-instruction.txt` 汇总任务文本；提取 `350—500字`、`500—700字`、`to N words`、`between A and B words`、`不超过 N 字` 等范围；语言按声明或字符占比自动判定。官方 C01–C03 的字数写在 `input.json.task`，因此必须合并多源。
2. **材料定位**：支持 `materials` 按 `material_base` 相对 `case.json`/`input.json` 解析，并辅以 `materials/` 目录递归收集；跳过 `case.json`、`task.md` 等非材料文件。
3. **构建证据脊柱**：提纲（`case.outline`、Markdown 表格、标题分组列表）、结构化 `evidence.json`（字段标签映射）、带标签记录行三源合并；`_merge_units` 按归一文本、数字集合与 token 重叠去重，保留锚点最丰富的措辞；提纲来源状态优先；`classify` 分配 11 种角色；带点估计/区间的独立验证批次归为 `stage`。
4. **合并同数值结果**：`coalesce_results` 将携带相同数值的阴性结果并入点估计句，保留全部锚点与阴性极性。
5. **四层直接综合**：发现与机制 → 设计与分组/检测与统计 → 适用边界/统计功效/放大范围 → 开放问句与后续工作。开放问题**从落笔即为问句**并附「现有材料尚未记录这一点，仍有待后续试验核实」；机制保留原有限定词；边界与设计层做覆盖判定，不重复同义边界。
6. **补足**：不足下限时按「可选单元织入对应层 → 第二层逐单元成句（主题引导）→ 接地衔接句（仅复述边界/功效/放大关系）」补足，不引入新材料事实、不追加参数清单。
7. **验证与回退**：`verify.audit` 跑 V1–V5；失败则改用逐字综合并重验，记录 `verbatim_fallback`；仍存在未通过项或交付缺口则 `partial`，无可提取单元则 `failed`。

**复用**：换一份 `case.json`/`input.json` 与材料目录即可，不改代码；中英文自动切换；提纲形式兼容表格/列表/JSON/前缀行；`--work` 写出 `spine.json` 便于复核每条主张的角色与锚点。

## 好效果

**实际做过的验证**（本地实跑，非官方评测分数）：

- **合成示例 `SYN-DW01-01`**（350—500 字，表格提纲 + `evidence.json` + `evidence.md`）：`discussion.md` 401 字在目标范围内，`status=complete`，`verification_report.passed=true`，V1–V5 计数全 0；正文四段连贯：发现含 42.6/31.2 g/L 及区间、8.4/8.1 g/L 及「差异未达到显著（p = 0.31）」、机制「可能部分与…溶氧水平有关」；设计段交代 24 批、非随机、未设盲、培养/检测/取样/统计；边界段仅保留放大范围 200 L 中试罐、单厂单批次；开放问题「两厂的补料流速是否存在差异？」与后续工作成段。边界「未随机化也未设盲」被判定已被设计层覆盖，不再单独重复。
- **C03 形态多源示例**（500—700 字，含功效范围与独立验证）：`status=complete`，517 字；独立验证批次 43.5 g/L（95% CI 40.8–46.2）进入发现层，功效「0.80 / 不少于 8.0 g/L」与放大边界准确保留；零验证发现。
- **英文示例**（90—320 words）：`status=complete`，156 words；「It remains an open question whether an unmeasured factor also shaped reaction time…」保持开放结构，阴性结果与机制限定保留。
- **`python3 scripts/selfcheck.py` → PASS 16/16，退出码 0**。反向断言（证明验证层真的会拒绝坏稿）：
  - 将开放问题改写成「未被控制，这是一处设计缺陷」→ 报 V1；
  - 删除开放问题 → 报 V1；
  - 追加「由于本研究的局限，结果可能不准确，有待进一步研究」→ 报 V2；
  - 删除区间锚点或把 42.6 改成 55.8 → 报 V3；
  - 删掉「可能部分」、改成「证明…导致了这一差异」、把阴性改成「差异显著」→ 均报 V4；
  - 追加表格 / 把字数范围改为 900—1200 → 报 V5；
  - 缺输入目录 → `case_id=unknown`、`status=failed` 且 `limits` 如实列出；缺 `case_id` → `unknown` 且写入 `uncertainty`/`limits`。
- **修掉的真实问题**：独立验证批次曾被误判为放大边界（已按点估计/区间改归 `stage`）；短边界句「分组按批次顺序分配，未随机化也未设盲」曾因词重叠阈值 0.55 漏判覆盖导致重复段（已引入同义词归一与关键词标记判定）；C03 字数曾停在 461 不足 500（已加入接地重排，未使用空洞总结句）。

**仍会失败或有限制**：

- 只检措辞、结构、锚点与极性不变量，不检事实真假。
- V1 依赖与待核实项的 topic token 重叠，完全不沾边的改写缺陷会漏检。
- V2 为显式短语清单（见 `verify.CAVEAT_PHRASES`），清单外空退让不抓——有意保持窄以避免误删必要限定。
- 字数不足时依赖材料已有单元与既有边界关系接地补足，材料单元过少时如实 `partial`。
- `examples/synthetic/` 是合成示例，不是官方 C01–C03 答案，也未在官方 Harness 上跑过，不报分数预期。
