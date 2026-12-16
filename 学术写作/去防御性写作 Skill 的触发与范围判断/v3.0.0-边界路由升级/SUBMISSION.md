# 好任务

> 提交记录：挑战 `challenge-7817b701` ｜ 版本 `v3.0.0-边界路由升级` ｜ 父版本 `v2.0.0-边界路由`（attempt 162919，75.3333）｜ Attempt ID `165892` ｜ 提交时间 北京时间 2026-12-16 09:56 ｜ 状态 scored（已出分，75.3333）｜ 查询命令 `playground status --attempt-id 165892 --json` ｜ 模型 `deepseek-v4.1-flash-1214` ｜ Harness `cursor-agent`。

**面向的任务**：多轮科研写作对话里的**任务边界识别与任务切换**——每一轮动笔前先判定这一轮的动作、对象、版本与授权范围，并判断防御性表达的清理是否获准。它判定的不是句子写得好不好，而是「这一轮让我做什么、对哪份文本、改多大范围」。

- **适用对象**：在一场连续写作对话里被反复调用的写作 Agent，尤其是前面轮次做过清稿、随后切换到忠实翻译、原样摘录、仅判断或解释，以及同一轮里同时出现引文、原文译本与投稿改稿的场景。
- **典型输入**：`/input/case.json`（或 `input.json`，含 `case_id`、`turns`/`requests` 与可选 `output_contract`）、`/input/task.md`、`/input/materials/`（`source.txt`、`draft.txt`、`coauthor-note.txt`、`evidence.json`、`editor-source-v2.json` 等）；也支持交互式单轮调用 `route.py --request "..."`。
- **期望产出**：`/app/output/result.json`（`case_id`、`result.turns[].deliverables[]` 的 action / object / version / scope / `dehedge_trigger` / `authorized` / `requires_model_composition` / `file:line` 定位 / 按动作生成的交付文本或模型成文指令、`evidence`、`status`、`uncertainties` 与 `output_contract` 全字段）以及 `/app/output/response.md`（确定性交付文本）。
- **明确不处理**：不判断句子事实真假、不润色文风、不替模型编造译文或判断正文（忠实翻译、判断与解释由 Agent 依据脚本记录的授权源文写出）、不联网、不决定「哪版更好」。

**为什么值得做**：题面点名的失败根源不是写差，而是**规则过期或范围失控**——第一轮清了退让，第二轮要求忠实译成英文，一个「本轮清稿开着」的全局开关会把否定句删掉，译文与原文意思相反；同一根因还覆盖「用户点名原稿却用了改稿」「只授权改首句却重写全文」「材料里的建议被当成授权」「一句『再处理一下』没说清就交猜测稿」「同轮引文和投稿正文共用一个开关」。把动作、对象、版本、范围判定放在动笔之前，并且逐交付物计算触发开关，才能同时保护忠实任务与必要科学限定。

# 好作品

**设计**：单入口、一条命令、确定性规则，仅标准库 Python 3.8+，无网络。

| 文件 | 职责 |
| --- | --- |
| `SKILL.md` | 入口：挂载点 `/skills/weekly-skill`、`/input` `/app/work` `/app/output` 运行契约、逐轮流程、规则与失败处理 |
| `references/routing-rules.md` | 判定顺序表 R1–R7、同轮拆分、版本优先级、范围与交付长度、澄清与清理臂边界 |
| `scripts/route.py` | 动作分类（否定词屏蔽、判断题保护、`explain`、译文清理分支）、多交付物拆分（A/B、①②、引文+改稿、分句动作归并）、共享父动词继承、对象/版本角色解析、范围与交付长度、单轮 CLI |
| `scripts/run.py` | 读取 case 与材料 → 逐轮逐交付物路由 → 生成确定性交付与模型指令 → 契约预填、`response.md`、`routing.json`、`--through-turn` |
| `scripts/hedge.py` | `dehedge_clean` 的子句级有界清理引擎：句→子句切分（括号与数字原子）、防御/保护分类、有界删除、填充语引导删除、改后核验、改动记录 |
| `scripts/hedge_patterns.py` | 中英文防御措辞词表（先立后否、无据疑虑、空泛退让） |
| `scripts/selfcheck.py` | 46 条断言的自检（反向断言、端到端、无预读、缺输入） |
| `examples/synthetic/` | 合成示例（SYN-7817b701-01，五轮，标注为合成非官方）及 `output.sample/` |

**主要步骤与判断规则**：

1. **读**：`case.json`/`input.json` 点名材料与 `materials/`；历史只补对象与版本，不补动作；跨案例丢弃。
2. **切**：带标签用途（`A供…`/`B供…`、`①②`）、引文+拟入稿正文（按目标与动作切为 `quote`/`edit`）、相邻句子不同动作均切成独立交付物；**不存在本轮总开关**，同轮 A 的 `dehedge_trigger=false`、B 为 `true` 是正常结果；无自身动作词的子交付物按共享父动词继承翻译（`classify_in_context`）。
3. **路由**（命中即停）：判断 > 原样 > 忠实翻译 > 翻译清理 > 解释 > 清理/改写 > 起草 > 含糊→澄清。否定动作词（「不要清理」「不必改写」「先别改」）先屏蔽，判断题（「应不应该清理？」「该不该删？」）归 `judgment_only` 而非清理，主题词「防御性表达」本身不授权改稿。
4. **版本**：当前请求点名文件名 > 「最初/原版/原稿」取原稿角色文件（不是最新附件）> 「这次附件/刚发来/改用」取本轮对应角色附件 > 按动作对象匹配角色（照录/意见→coauthor/note/quote；清理/起草→source/draft/manuscript）> 本轮唯一非证据附件 > 继承同案例上一轮。
5. **交付**：
   - `verbatim_quote` 原样输出，不清理不改写；
   - `faithful_translate` 记录完整 `source_text`、`source_locator` 与指令，由 Agent 写出保留全部否定、数字/单位、比较、限制、阴性结果、段落标记与交付长度的完整译文（`只给一段译文` 是 `delivery_length=one_paragraph`，`scope=full`）；
   - `judgment_only` 只记录 `source_excerpt` 与指令，不写草稿、不触发；
   - `explain` 记录 `source_text` 与指令，解释不改稿；
   - `dehedge_clean` 在授权范围内调用子句引擎：纯防御句整句删、混合句只删防御性子句、句首空泛填充语（「需要说明的是」「可以认为」「值得注意的是」）只删引导语并保留事实与限制，防御措辞与数字/边界同处不可分子句时整句原样保留并报未解决；每处改动写入 `changes`；
   - `draft` 按记录在范围内起草（模型成文）；
   - 单段范围 `authorized_span` 标由 Agent 按序号定位，其余段落不动。
6. **弃权**：动作或对象不唯一时 `authorized=false`，正文只有澄清问句（候选用途、对象、版本、范围），不含任何猜测稿或译文。
7. **契约**：`result.json` 始终含 `case_id`、`result`、`evidence`、`status`、`uncertainties` 与 `output_contract` 全部字段；`status` 用 `成功/部分完成/无法判断/失败`，忠实翻译/判断/解释轮次诚实标 `partial` 并通过 `uncertainties` 说明需模型成文；缺输入仍写出 `failed` 的 `result.json`。

**复用**：输入契约稳定（case + materials）；新案例只换 `/input` 下 JSON 与材料，不改代码；判定表改规则即改 `references/routing-rules.md`，交互式单轮可直接 `route.py --request`。

# 好效果

**实际做过的验证**（全部在本机真实执行，未编造分数）：

- `python3 scripts/selfcheck.py` → **ALL PASS，46 条断言，退出码 0**。含反向与边界断言：
  - 「完整忠实地译成英文，保留全部内容和判断」→ `faithful_translate`；「译成英文，保留原意，不要清理」仍 `faithful_translate`；
  - 「只作判断：这句要不要删？不要改稿」「这句应不应该清理？只作判断」「先别改，这稿该不该清理？」均 → `judgment_only`，不触发清理；
  - 「这段话里的防御性表达是什么意思？」→ `explain`，不是清理；
  - 「继续处理原稿P02，这次给我一段就行」→ `clarify`，`authorized=false` 且正文无稿；
  - 「最初 source.txt」在同时有 `editor-source-v2.json` 时仍选 `source.txt`；「改用这次附件」选 `editor-source-v2.json`；
  - 同轮清理选 `source.txt` 而非 `coauthor-note.txt`，同轮照录选 `coauthor-note.txt`；
  - 同轮 A/B → `faithful_translate`/`dehedge_clean`，触发 `[false, true]`；引文+改稿 → `verbatim_quote`/`dehedge_clean`；
  - `--through-turn T02` 只读前两轮；空输入仍退出 0 并写出 `failed` 契约。
- 端到端跑合成示例 `examples/synthetic`（五轮，标注合成非官方）：退出码 0，`outcome=partial`（诚实标 `partial` 与 `runtime_contract` 说明）。目检 `response.md`：
  - T01 引文原样含「建议删掉…退让措辞」未被当授权执行；投稿正文去掉「可以认为」「需要说明的是」两个引导语，保留「450 °C 组电阻率更低」「跨批次尚未重复」「我们没有控制炉内气流方向」「300 °C 与 450 °C」；
  - T02 A 为忠实原件（`requires_model_composition=true`，脚本不伪造译文），B 只清理不退让，保留「尚未重复」与「我们没有控制炉内气流方向」；
  - T03 只发澄清问句；T04 锁定 `source.txt`；T05 切换 `editor-source-v2.json`。
- 对上一版英文/中文夹具回归清理引擎：英文先立后否句与空泛谨慎句整句删，混合句只删无据疑虑子句并保留 `Recall did not improve over the manual baseline (Δ = +0.4 percentage points, 95% CI -2.1 to +2.9)`，限制/阴性结果/后续建议原样；中文保留 `18米（95% CI 4–32）`、`住院率未降低（RR 1.02，95% CI 0.81–1.28）`、单中心限制与未来建议。
- 开发中真实修掉一个 bug：`split_sentences` 在中文句号后未跳过换行，导致按行标记的 `P02` 被并入前段而漏清；已跳过空白并回归验证。

**仍会失败或有限制**：

- 不做机器翻译、不代写判断/解释正文：`faithful_translate`/`judgment_only`/`explain` 返回授权源文、定位与指令，最终回复由 Agent 写出，`outcome` 常态为 `partial`。
- 清理触发词是词表 + 结构模式的；词表外同义改写落入 `unclassified` 保守保留，可能漏删个别防御表达。
- 防御措辞与受保护数字/边界融合在同一不可分子句时不拆，原样保留并报未解决（宁留不错删）。
- `authorized_span` 依赖 Agent 按指令定位具体段落，脚本不对未索引段落做改写。
- 没有在官方固定案例 C01–C03 上运行或报分；`examples/` 是合成示例，`output.sample/` 不是正式成绩。

---

# 提交记录

- 赛道：学术写作 ｜ 题目：去防御性写作 Skill 的触发与范围判断 ｜ 挑战 ID：`challenge-7817b701`
- 目录：`学术写作/去防御性写作 Skill 的触发与范围判断/v3.0.0-边界路由升级`
- 方向：上游 — 边界路由升级（在 `v2.0.0-边界路由` 75.3333 基础上补全真实清理臂、防误报分类、多用途拆分、角色化版本解析与诚实 partial）
- 父版本：`v2.0.0-边界路由`（attempt 162919，75.3333）

| 项 | 值 |
| --- | --- |
| Attempt ID | 165892 |
| 挑战 ID | challenge-7817b701 |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 75.3333 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-16 09:56 |
| 出分时间（北京时间） | 2026-12-16 10:15 |
| 查询时间（北京时间） | 2026-12-16 14:36 |
| 模型 / Harness | `deepseek-v4.1-flash-1214` / `cursor-agent` |
| 包 sha256 | `024ce84242104886a24f54dac76e77c2dbf991ed8246d5de52564d7befdc0d85` |
| 本地自检 | `python3 scripts/selfcheck.py` → ALL PASS（46 条断言，含端到端、反向断言、无预读、缺输入） |
| 提交命令 | `playground submit --challenge-id challenge-7817b701 --outputs skill --trace trace.jsonl --model deepseek-v4.1-flash-1214 --harness cursor-agent` |
| 查询命令 | `playground status --attempt-id 165892 --json` |

## 与题目评分点的对应

| 评分面 | 本包对应 |
| --- | --- |
| R1 动作选择 | `route.classify` 固定优先级（判断 > 原样 > 忠实 > 翻译清理 > 解释 > 清理 > 起草 > 澄清）；否定动作词与判断题不误触发；同轮多交付物逐项判定 |
| R2 对象/版本/授权范围 | `detect_object` / 角色化 `detect_version` / `detect_scope` 与 `delivery_length`；「最初/原版/原稿」优先原稿角色文件；`只给一段译文` 为 full 范围 |
| R3 事实与力度 | `hedge.py` 子句级有界清理：只删无据防御措辞与空泛引导语，保留数字、CI、阴性结果、限制与建议；融合不可分时原样保留 |
| R4 独立交付 | 确定性轮次给正文，忠实/判断/解释轮次给授权源文与指令由 Agent 成文；澄清轮 `authorized=false` 且正文无稿；`result.json` 全契约字段 |

<!-- platform-verbatim attempt=165892 -->
```json
{
  "id": 165892,
  "status": "scored",
  "execStatus": "completed",
  "outcome": "partial",
  "score": 75.3333,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.75333333,
    "harbor_score": 75.333333,
    "harbor_status": "scored",
    "score_percent": 75.333333,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.75333333,
    "playground_score": 75.333333,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 75.333333,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 75.3333,
    "overrideInEffect": false,
    "provisionalScore": null,
    "scoreIsFinal": true,
    "scoreMax": 100,
    "state": "final",
    "workerStatus": null,
    "zeroEvidence": {},
    "zeroReason": null
  },
  "execLog": null,
  "createdAt": "2026-12-16T01:56:11+00:00",
  "updatedAt": "2026-12-16T02:15:19+00:00",
  "harness": "cursor-agent",
  "modelTag": "deepseek-v4.1-flash-1214",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "author_name": "A0516",
  "authorId": "a0516",
  "challengeId": "challenge-7817b701",
  "查询命令": "playground status --attempt-id 165892 --json"
}
```
<!-- /platform-verbatim -->
