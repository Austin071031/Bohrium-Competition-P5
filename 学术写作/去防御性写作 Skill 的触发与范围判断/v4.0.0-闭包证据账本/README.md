# turn-ledger

多轮科研写作对话的**闭包证据账本与可验证合成**：先把材料切成 SHA-256 锚定的段落块，
再把每一轮每个交付物绑定到授权块集合与约束表；确定性动作直接交付已认证回复，
模型成文动作拿到机器可核对的成文约束，写完后用同一张约束表复核。

- **方向**：从纯上游路由转为「上游路由 + 哈希账本 + 闭包约束 + 成文后复核」；
  父版本 `v2.0.0-边界路由`（attempt 162919，75.3333）。
- **入口**：`SKILL.md`；规则与约束表唯一依据 `references/turn-ledger-rules.md`。
- **本版相对 v2.0.0 / v3.0.0 的升级**：见 `CHANGELOG.md`。

## 安装与运行

Harbor 挂载到 `/skills/weekly-skill`。评测逐轮呈现请求，每轮运行：

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --request "本轮请求原文" --attachment source.txt --work /app/work --output /app/output
```

模型写完忠实翻译 / 判断 / 解释 / 起草后复核：

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --replies /app/work/replies.json --work /app/work --output /app/output
```

批量形状或本地合成示例：

```bash
python3 /skills/weekly-skill/scripts/run.py --input /input --work /app/work --output /app/output
python3 /skills/weekly-skill/scripts/run.py --input examples/synthetic --work /tmp/w --output /tmp/o
python3 /skills/weekly-skill/scripts/run.py --input examples/synthetic --through-turn T02 --work /tmp/w --output /tmp/o
python3 /skills/weekly-skill/scripts/selfcheck.py
```

只用标准库（Python 3.8+），不联网。

## 输入与输出

- 输入：`/input/materials/` 下的 `source.txt`、`coauthor-note.txt`、`editor-source-v2.json`、
  `evidence.json` 等；可选 `/input/case.json` 或 `/input/input.json`（含 `requests` 指针）。
- 输出：
  - `/app/output/result.json`：`case_id`、`result.turns[].deliverables[]`（含 action / object /
    version / scope / `dehedge_trigger` / `authorized` / `source_locator` / `source_text` /
    `eligible_chunks` / `closure` / `compose_brief` / `text`）、`evidence`、`status`、
    `uncertainties`、`output_contract`；
  - `/app/output/response.md`：确定性交付文本（原样引文、认证清理稿、澄清问句）；
  - `/app/output/evidence_ledger.json`：带 SHA-256 的材料账本；
  - `/app/output/invariants_audit.json`：逐交付物约束核验与 C1–C6 契约结果；
  - `/app/output/reply_audit.json`（运行 `--replies` 后）：模型回复复核与修复提示；
  - `/app/work/closures.json`、`/app/work/turn_history.json`：中间记录。

## 目录

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：逐轮强制流程、运行契约、约束要点、失败处理 |
| `SUBMISSION.md` | 题目要求的提交说明（好任务 / 好作品 / 好效果） |
| `references/turn-ledger-rules.md` | 材料账本、版本/块选择、闭包、约束表 L1–L7 |
| `scripts/run.py` | 逐轮 `--request` 模式、批量模式、`--replies` 复核、stdout 摘要 |
| `scripts/ledger.py` | 哈希账本、闭包约束、确定性候选认证、成文约束、C1–C6 契约 |
| `scripts/route.py` | 动作分类（否定词/判断题保护）、多交付物拆分、对象/版本/范围 |
| `scripts/hedge.py` + `scripts/hedge_patterns.py` | 子句级有界清理引擎与中英文防御措辞词表 |
| `scripts/selfcheck.py` | 69 条断言自检（账本、版本、约束正反例、端到端、复核、逐轮历史） |
| `examples/synthetic/` | 合成示例（标注为合成，非官方 C01–C03）及 `output.sample/` |

## 局限

- 不生成机器译文或判断正文：`faithful_translate` / `judgment_only` / `explain` / `draft`
  由 Agent 依据 `source_text` + `compose_brief` 写出并用 `--replies` 复核，`outcome=partial`。
- 清理触发依赖词表 + 结构模式；词表外表达保守保留并可能记 `unclassified`。
- `K4_negation_balance` / `K5_full_length` 是启发式计数与句数比，文风质量仍由 Agent 负责。
- 逐轮历史写在 `/app/work/turn_history.json`；若宿主在两轮之间清掉 `/app/work`，需显式传
  对象/版本或改用批量 `case.json` 形状。
- `examples/` 为合成示例，不是官方固定案例；`output.sample/` 不是正式成绩。
