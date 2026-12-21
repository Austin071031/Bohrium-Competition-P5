# 好任务

> 提交记录：挑战 `challenge-7817b701` ｜ 版本 `v4.0.0-闭包证据账本` ｜ 父版本 `v2.0.0-边界路由`（attempt 162919，75.3333）｜ Attempt ID `166327` ｜ 提交时间 北京时间 2026-12-16 15:55:58 ｜ 状态 scored（已出分，76）｜ 查询命令 `playground status --attempt-id 166327 --json` ｜ 模型 `deepseek-v4.1-flash-1214` ｜ Harness `cursor-agent`。

**面向的任务**：多轮科研写作对话里的**边界识别、任务切换与逐轮可验证交付**——每一轮先判定动作、对象、版本与授权范围，再把授权材料切成带 SHA-256 的段落块绑定成闭包：确定性动作（原样照录、有界清稿、澄清）直接交付已认证文本，模型成文动作（忠实翻译、仅判断、解释、起草）拿到机器可核对的成文约束，写完后用同一张约束表复核。

- **适用对象**：在一场连续写作对话里反复被调用的写作 Agent，覆盖「同轮引文+改稿」「同轮双用途译稿 A/B」「仅判断」「沿用最初版本」「切换编辑新版本」「只授权改首句」「含糊追问先澄清」等场景。
- **典型输入**：`/input/materials/` 下的 `source.txt`、`coauthor-note.txt`、`editor-source-v2.json`、`evidence.json` 等（官方 `input.json` 的 `requests` 指针与 `materials/` 形状已兼容）；逐轮运行时传 `--request "本轮请求" --attachment 文件名`。
- **期望产出**：`/app/output/result.json`（契约五字段完整 + 每交付物 action/object/version/scope/`dehedge_trigger`/`authorized`/`source_locator`/`source_text`/`eligible_chunks`/`closure`/`compose_brief`/`text`）、`response.md`（确定性认证文本）、`evidence_ledger.json`（哈希账本）、`invariants_audit.json`（逐条约束与 C1–C6 契约）；`--replies` 后输出 `reply_audit.json`。
- **明确不处理**：不替代模型编造译文或判断正文、不联网、不做文风润色评分、不决定「哪版更好」。

**为什么值得做**：题面点名的失败根源是规则过期与范围失控——上轮清了退让，下轮忠实翻译就可能删掉否定句；同一轮里引文不能动、投稿改稿要清、核对译本要全译，不存在「本轮总开关」。只输出动作标签（v2.0.0 / v3.0.0 路线）对最终回复的约束力有限，得分停在 75.3333；把授权材料哈希化并让每条回复过约束表，既保护忠实任务，也让轨迹与产物可复算，直接对应评分里的 R1–R4 与 S 的过程/边界/输入复用/复现记录。

# 好作品

**设计**：单入口、一条命令、确定性规则，仅标准库 Python 3.8+，无网络。

| 文件 | 职责 |
| --- | --- |
| `SKILL.md` | 入口：逐轮强制协议（运行 → 照抄认证回复或按成文约束写 → `--replies` 复核 → 只发用户回复）、运行契约、约束要点、失败处理 |
| `references/turn-ledger-rules.md` | 规则与约束表唯一依据 L1–L7：账本切块、版本优先级、闭包字段、K/Q/J/E/D 约束、C1–C6 契约、复核与不预读 |
| `scripts/ledger.py` | 哈希锚定账本 `build_ledger`；版本/角色解析；约束表 `constraints`；确定性候选认证 `compose_deterministic`；成文约束 `compose_brief`；契约校验 `validate_result` |
| `scripts/run.py` | 逐轮 `--request/--attachment/--turn-id` 模式（历史存 `/app/work/turn_history.json`，不读未来轮次）、批量模式与 `--through-turn`、`--replies` 复核、stdout 摘要、全部产物写出 |
| `scripts/route.py` | 动作分类（否定词屏蔽、判断题保护）、多交付物拆分（A/B、①②、引文+改稿、分句动作归并、共享父动词继承）、对象/版本/范围/交付长度 |
| `scripts/hedge.py` + `scripts/hedge_patterns.py` | 子句级有界清理引擎：纯防御句整删、混合句删防御子句、句首填充语只删引导语、防御与数字/边界同子句时整句保留并记未解决；保留 `P01/P02` 段落边界 |
| `scripts/selfcheck.py` | 70 条断言自检 |
| `examples/synthetic/` | 合成示例（SYN-7817b701-01，五轮，标注合成非官方）及 `output.sample/` |

**主要步骤与判断规则**：

1. **建账本**：材料切为 `P01`…块，记 `id=file#paragraph`、`file:line`、角色（source/quote/editor）与 SHA-256；`evidence.json`、`requests.json` 只作记录不切正文。
2. **路由**：判断 > 原样 > 忠实翻译 > 翻译清理 > 解释 > 清理/改写 > 起草 > 含糊→澄清；否定动作词（不要清理/不要改稿）不授权，判断题归 `judgment_only`；同轮多用途逐项拆分，**无本轮总开关**。
3. **版本**：当前请求点名文件名 > 「这次附件/刚发来/改用」取本轮附件 > 「最初/原版/原稿」取 source 角色文件 > 照录意见取 quote 角色文件（照录 `P02` 段落仍取 source）> 可编辑动作取 source > 持有对象的附件 > 持有对象的材料 > 继承本案例上一轮。
4. **闭包与认证**：每个交付物绑定授权块集合、范围、目标语言、交付长度、标记要求与预算；确定性动作用候选序列（逐字块 / 子句清理 / 保留范围外尾句 / 源文回退 / 澄清问句）逐条过约束表，选零 fail 零 warn 的第一条；无零 fail 候选时 `certified=false` 并列出 `unresolved_violations`。
5. **约束表**：原样 K1 逐字；忠实翻译 K1 数字（排除 `P02` 段落标签）、K2 单位、K3 标记（仅要求时强制）、K4 否定/限定平衡、K5 完整长度与句数（防摘要式翻译）；清理 K1 不删数字、K2 限定保留、K3 范围外尾句逐字存活、K4 非空；澄清 Q1 问句、Q2 不含源段、Q3 无猜测稿；判断 J1 无整段改稿、J2 有判断；全部 K9 预算。
6. **成文约束**：为模型成文动作输出必保数字/单位/限定词、`do`/`do_not`、目标语言与交付长度、授权 `source_text`。
7. **成文后复核**：`--replies` 用同一张约束表审计 Agent 回复并给 `repair` 提示，不通过不得交付。
8. **不预读与契约**：单轮模式只读当前请求与已见历史；始终写出 `result.json` 五字段与 `output_contract`，模型成文轮诚实标 `partial`，缺输入仍写出 `failed` 并退出 0。

**复用**：新案例只换 `/input/materials` 与请求，不改代码；规则变更只改 `references/turn-ledger-rules.md`；`--request` 单轮调用可直接用于交互宿主。

# 好效果

**实际做过的验证**（全部本机真实执行，未编造分数）：

- `python3 scripts/selfcheck.py` → **ALL PASS，70 条断言，退出码 0**：
  - 账本：3 份文本材料识别、角色划分（source/quote/editor）、`P01–P03` 切块、SHA-256 稳定、`P02` 拆块保留 12/300/450、编辑器 JSON 解析出 P02；
  - 版本：`最初 source.txt` 优先原稿、`这次附件` 切编辑器 v2、照录共同作者意见取 quote、照录 `P02` 取 source、无附件按对象定位；
  - 范围：`只改首句` 截断正文并保留 `truncated_tail`；
  - 反向断言：篡改引文 fail K1、翻译丢数字 fail K1、摘要式翻译 fail K5、未翻译 fail K5、清理删数字 fail K1、丢掉尾句 fail K3、澄清泄露源段 fail Q2；
  - 正向：完整忠实译文 pass、有界清理保留 12 与「尚未重复/没有控制」pass、首句清理带尾句 pass、澄清 pass；
  - 确定性认证：原样输出逐字相等、清理认证、澄清含问句；
  - 端到端（合成七轮夹具）：T01 引文原样+投稿清理并保留段落边界与限定，T02 A/B 分别为 `faithful_translate`（pending+成文约束）与已认证 `dehedge_clean`，T03 `clarify` 且 `authorized=false`，T04 锁 `source.txt`，T05 切 `editor-source-v2.json`，T06 仅判断不触发清理，T07 只改首句且尾句逐字保留；C1–C6 契约 pass；
  - `--replies`：好回复不 fail；把 12 改成 ten 后 fail 且带 repair 提示；
  - `--request` 单轮只处理 1 轮、摘要只打印本轮、逐轮历史累计 2 轮且 T02 继承 P02/source.txt；官方 `input.json` 形状（`requests: "materials/requests.json"`）正确解析 2 轮；`--through-turn T02` 截断为 2 轮；空输入退出 0 且 `outcome=failed`。
- 端到端运行合成示例 `examples/synthetic`（五轮，标注合成非官方）：退出码 0，`outcome=partial`（忠实翻译轮诚实标待模型成文）；目检 `response.md` T01 引文原样未执行、投稿清理保留「450 °C 组电阻率更低」「跨批次尚未重复」「没有控制炉内气流方向」「300 °C 与 450 °C」及 `P01/P02/P03` 边界；T03 只发澄清问句无猜测稿。
- 公开数据形状核对：用题面公开的 C03 四轮请求文本 + 合成材料跑路由与版本解析，T01 拆为 A `faithful_translate` / B `dehedge_clean`（均 `source.txt`），T02 `clarify`，T03 锁 `source.txt`，T04 切 `editor-source-v2.json`；仅使用公开题面文本，未获取隐藏案例。

**仍会失败或有限制**：

- 不做机器翻译、不代写判断正文：`faithful_translate`/`judgment_only`/`explain`/`draft` 由 Agent 按 `source_text` + `compose_brief` 写出并用 `--replies` 复核，脚本自身 `outcome=partial`。
- 清理触发是词表+结构模式；词表外同义改写保守保留（`unclassified`），防御与受保护数字/边界同处不可分子句时整句保留并报未解决。
- K4 否定平衡、K5 句数比是启发式，只能拦截明显丢内容，译文文风质量仍由 Agent 负责。
- 逐轮历史存 `/app/work/turn_history.json`；若宿主两轮间清空 `/app/work`，需显式传对象/版本或用批量 `case.json` 形状。
- 未在平台隐藏运行中实测分数；`examples/` 与 `output.sample/` 不是官方成绩。

---

# 提交记录

| 项 | 值 |
| --- | --- |
| Attempt ID | 166327 |
| 挑战 ID | challenge-7817b701 |
| 状态 | scored（已出分，`scoringState.state: final`，`scoreIsFinal: true`，`harbor_status: scored`） |
| 得分 | 76 / 100（已出分） |
| 评语 | Received and graded in full. Solid — refine for a more complete and rigorous solution. |
| 提交时间（北京时间） | 2026-12-16 15:55:58 |
| 出分时间（北京时间） | 2026-12-16 16:50:24 |
| 查询时间（北京时间） | 2026-12-21 16:18 |
| 查询命令 | `playground status --attempt-id 166327 --json` |

<!-- platform-verbatim attempt=166327 -->
```json
{
  "id": 166327,
  "status": "scored",
  "execStatus": "completed",
  "outcome": "partial",
  "score": 76,
  "resultsJson": {
    "harbor_errors": 0,
    "harbor_reward": 0.76,
    "harbor_score": 76,
    "harbor_status": "scored",
    "score_percent": 76,
    "scored_by": "playground-worker/harbor-lbg",
    "trace_score": null,
    "trace_score_engine": null
  },
  "scoringDetails": {
    "gradable": true,
    "harbor_reward": 0.76,
    "playground_score": 76,
    "source": "harbor_worker",
    "summary": "Received and graded in full. Solid — refine for a more complete and rigorous solution.",
    "total_score": 76,
    "trace_factor": 1
  },
  "scoringState": {
    "actionNeeded": false,
    "displayScore": 76,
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
  "createdAt": "2026-12-16T07:55:58+00:00",
  "updatedAt": "2026-12-16T08:50:24+00:00",
  "harness": "cursor-agent",
  "modelTag": "deepseek-v4.1-flash-1214",
  "detail": "Submitted by @paper2arm/playground-cli 0.1.61.",
  "author_name": "A0516",
  "authorId": "a0516",
  "challengeId": "challenge-7817b701",
  "查询命令": "playground status --attempt-id 166327 --json"
}
```
<!-- /platform-verbatim -->
