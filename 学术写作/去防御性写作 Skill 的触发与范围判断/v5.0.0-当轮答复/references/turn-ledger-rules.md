# 闭包证据账本规则（scripts/ledger.py 的唯一依据）

本版在边界路由（`scripts/route.py`，动作/对象/版本/范围）之上增加一层**可复算的闭包**：
把材料切成带 SHA-256 的段落块，每一轮每一个交付物绑定一份授权块集合与约束表，
任何回复（脚本生成的或模型写的）都要通过同一张约束表才能被认定为已认证。

## L1 材料账本（build_ledger）

- 扫描 `/input/materials/` 与 `/input/` 下的 `.txt` / `.json` / `.md`，跳过
  `evidence.json`、`requests.json`、`case.json`、`input.json`、`task.md`（它们是记录或请求，不是正文）。
- 纯文本按 `P01`–`P99` 段落标记切块，无标记时按行/段编号；JSON 解析 `paragraphs[].text`
  或 `P02`/`text` 键。
- 每块记录：`id = 文件名#段落号`、`locator = 文件名:行号`、`paragraph`、`sha256`（64 位）、
  `sha16`、字符数与原文。整份文件另记 `sha256`。
- 角色（role）按文件名与内容推断：
  - `quote`：`quote` / `coauthor` / `collaborator` / `note` / `comment` / `review`，
    或含“建议/意见/照录/引文”且含“删掉/清理/退让”的文本；
  - `editor`：`editor` / `revised` / `v2` / `v3`，或正文含“编辑修订版”；
  - `source`：其余含 `source` / `draft` / `document` / `manuscript` / `original` 者。
- 账本写入 `/app/output/evidence_ledger.json`（与 `/app/work/evidence_ledger.json` 副本），
  任何判决都能只用账本里的哈希复算，不需要重读原始案件。

## L2 版本与块选择（resolve_version / chunks_of）

版本优先级（从高到低）：

1. 当前请求里写出的文件名；
2. “这次附件 / 刚发来 / 改用 / 换用 / 以这次 / 本次附件 / 这个附件” → 本轮附件；
3. “最初 / 原版 / 一开始 / 原始” → `source` 角色文件（优先 `source.txt`、`draft.txt`、
   `source-en.txt`、`document.json`），**不是**最新附件；
4. `verbatim_quote` 且对象是意见/引文/原话（请求或对象含“意见/引文/原话/note/quote/comment”）
   → `quote` 角色文件；照录 `P02` 段落仍取 `source`，不会误取共同作者意见；
5. 可编辑动作（`dehedge_clean` / `draft`）→ `source` 角色文件；
6. 本轮附件中持有被点名对象的文件；
7. 账本中持有被点名对象的文件；
8. 继承同一案例上一轮的版本；跨案例不继承。

对象过滤：`P01`–`P99` 精确取同名段落块。
范围：`first_sentence` 只取首句并把其余部分存为 `truncated_tail`（核验时要求原样存活）；
`full` 取整个对象。`只给一段译文` 是交付长度，不是源范围。

## L3 闭包（closure）

每个交付物一条闭包记录，写入 `/app/work/closures.json`：

| 字段 | 含义 |
| --- | --- |
| `turn_id` / `deliverable_id` | 所属轮次与同轮拆分后的交付物编号（`main`、`A`、`B`、`quote`、`edit`） |
| `action` | `verbatim_quote` / `faithful_translate` / `dehedge_clean` / `judgment_only` / `explain` / `draft` / `clarify` |
| `object` / `version` / `scope` | 对象、版本、授权范围 |
| `target_language` / `delivery_length` | 目标语言（仅显式要求翻译时设置）与交付长度 |
| `labels_required` | 仅当用户要求保留段落标记/编号时为 true |
| `eligible_chunks` | 授权块列表（含 `id`、`locator`、`sha256`、文本） |
| `chunk_hashes` | `id -> sha16`，用于复算 |
| `source_text` | 授权块拼接后的原文 |
| `budget` | 响应预算 `{response_tokens: 16384, model_requests: 64, seconds: 900}` |

确定性动作（`verbatim_quote` / `dehedge_clean` / `clarify`）由 `compose_deterministic`
依次尝试候选回复，取第一条零 `fail` 且零 `warn` 的候选（若都有告警取失败/告警最少者），
把结果、候选序列、每项约束的 `pass/warn/fail` 与修复提示写进闭包。无零 `fail` 候选时
`certified=false` 并在 `unresolved_violations` 里逐条列出，绝不静默放行。

模型成文动作（`faithful_translate` / `judgment_only` / `explain` / `draft`）的闭包
`certified=null`、`summary.overall=pending_model_composition`，并给出 `compose_brief`：
必须保留的数字、单位、标识符、限定词，`do` 与 `do_not` 清单，以及授权 `source_text`。

## L4 约束表（constraints）

| 动作 | 约束 ID | 判定 |
| --- | --- | --- |
| `verbatim_quote` | `K1_verbatim_exact` | 每个授权块逐字出现在回复中（允许合并多段），缺任一块即 `fail` |
| | `K1b_verbatim_whole` | 单块时回复含额外文字只 `warn`（要求只给引文）；纯引文 `pass` |
| `faithful_translate`（及跨语言清理） | `K1_numbers_preserved` | 源文每个数字在回复中都出现（含次数），缺一即 `fail` |
| | `K2_units_preserved` | 源文每个单位（`%`、`°C`、`mg`、`Hz`…）都出现，缺一即 `fail` |
| | `K3_ids_preserved` | 仅 `labels_required=true` 时要求段落/样本标识符；否则 `pass` |
| | `K4_negation_balance` | 否定/限定标记数与源文相比不得少于 `max(1, src-2)`，否则 `warn` |
| | `K5_full_length` | 长度比 < 0.2、仍是源语言、或 3 句以上源文被压成不足一半句数 → `fail` |
| `dehedge_clean` | `K1_numbers_preserved` | 授权范围内不得删除任何数字，缺一即 `fail` |
| | `K2_limits_preserved` | 源文中的限定词（尚未/没有/不能/不应/仅/但/可能/一个批次…）丢失只 `warn`，提示人工复核 |
| | `K3_out_of_scope_intact` | `first_sentence` 时首句之后的 `truncated_tail` 必须原样出现，缺一即 `fail` |
| | `K4_non_empty` | 清理后不得为空，为空即 `fail`（回退源文） |
| `clarify` | `Q1_is_a_question` | 回复必须含问句/请确认类措辞，否则 `fail` |
| | `Q2_no_draft_or_quote` | 不得包含任何长度 ≥ 10 的授权块原文，否则 `fail` |
| | `Q3_no_edit_proposal` | 不得出现“建议改为/改写如下/译文如下/here is the”等猜测稿，出现即 `fail` |
| `judgment_only` | `J1_no_rewrite_delivered` | 不得整段粘贴长度 ≥ 20 的源段（判断不是交改稿），否则 `fail` |
| | `J2_judgment_present` | 判断正文非空，否则 `fail` |
| `explain` | `E1_explanation_present` / `E2_not_edit` | 解释非空；解释不构成编辑授权 |
| `draft` | `D1_draft_present` / `D2_limits_kept` | 草稿非空；有来源的限定保留 |
| 全部 | `K9_fits_budget` | 估算 token 超过响应预算只 `warn` |

说明：

- **数字识别排除段落标签**：`NUM_RE` 要求数字前不是字母或数字，`P02` 不会被当成数字 `02`。
- **目标语言只来自显式翻译要求**：没有“译成英文/中文”等措辞时 `target_language=""`，
  同语言清理不会被误判为未翻译。
- **标记只在被要求时强制**：用户没有要求保留 `P01/P02` 时，`K3` 不制造告警噪声。
- 约束表只判断「有没有越界/丢内容」，不判断译文文风，也不替模型润色判断正文。

## L5 结果契约（validate_result C1–C6）

| ID | 检查 |
| --- | --- |
| `C1_contract_fields` | `case_id` / `result` / `evidence` / `status` / `uncertainties` 五个外层字段齐全 |
| `C2_turn_coverage` | 每个轮次有 `turn_id` 与至少一个交付物 |
| `C3_locators_present` | 至少一个交付物带 `file:line` 定位 |
| `C4_closure_provenance` | 每个闭包的 `eligible_chunks` 都能在账本中找到（不悬空） |
| `C5_clarify_unauthorized` | 所有 `clarify` 交付物 `authorized=false` |
| `C6_certification_honest` | `certified=false` 的闭包必须列出 `unresolved_violations` |

契约结果写入 `/app/output/invariants_audit.json`，`result.json` 固定预填
`case_id`、`result`、`evidence`、`status`、`uncertainties` 与 `output_contract` 全字段。

## L6 模型回复复核（--replies，可选）

评测主路径是当轮 stdout：确定性交付打印 `USER_REPLY`，模型成文打印 `WRITE_REPLY`。
`--replies` 只在需要核对已写出的译文/判断时使用。模型写完
`faithful_translate` / `judgment_only` / `explain` / `draft` 后，把回复写成：

```json
{"replies": [{"turn_id": "T02", "deliverable_id": "A", "reply": "…"}]}
```

运行 `run.py --replies /app/work/replies.json`，对每条回复执行同一张约束表，输出
`/app/output/reply_audit.json`（每条含 `status`、`checks` 与 `hint`）。出现 `fail` 时按
`repair` 提示重写后再次复核；连续不通过时保留告警并在主回复中诚实说明。

## L7 单轮交互与不预读

- 评测器逐轮呈现请求、不提前展示未来请求。宿主按轮调用：
  `run.py --request "本轮请求原文" --attachment 文件名 [--attachment …]`，
  `--turn-id` 省略时按 `/app/work/turn_history.json` 自动递增（`T01`、`T02`…）。
- 单轮模式只读 `materials/` 与已见历史；**不读取** `requests.json`。
- 无 `--request` 时也不打开 `requests.json` 或 `input.json` 的 `requests` 指针。
  只有本地夹具把 `turns` 直接写在 `case.json` 里时，才允许批量跑合成示例。
- 历史只用来延续对象与版本；动作仍只来自本轮请求。
- stdout：全部交付物都已认证时打印 `USER_REPLY`；否则打印 `WRITE_REPLY` 与锁定的 `SOURCE`。
