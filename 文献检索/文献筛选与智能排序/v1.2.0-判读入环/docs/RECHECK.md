# 复核说明（RECHECK.md）

`scripts/recheck.py` 是独立复核：**只读 `result.json` 与输入文件**，不重跑
`run.py`。用它验证"第二个人能否按记录逐条复算"。

## 1. 命令

```bash
python3 scripts/recheck.py --result /app/output/result.json --input /input
```

本地夹具：

```bash
python3 scripts/recheck.py --result /tmp/screen-rank-output/result.json --input "$SKILL/examples/traps/F1-标题陷阱"
```

退出码 0 = PASS，1 = FAIL；结果同时写进 `证据记录.recheck`。
`run.py` 每次运行结束都会对自己刚写的 `result.json` 跑一遍同样的独立复核，
PASS 才保持 `status=success/partial`，FAIL 会置 partial 并在 failures 列出。

## 2. 四条核验

| # | 核验 | 规则 |
| --- | --- | --- |
| 1 | 引文锚定 | 逐条把 `locator` 解析回输入文件字段（JSON 指针或 jsonl/csv 行），校验 `norm_ws(quote)` 是 `norm_ws(field)` 的子串；不可解析或子串失败记 FAIL；`quote_verification.failed` 必须为 0 |
| 2 | 分数可复算 | 用 `score_parts` + `ranking_rules.weights`（默认 0.45/0.25/0.15/0.10/0.05）重算 `score`，|差异| > 0.01 记 FAIL |
| 3 | 分层重放 | 用 `criteria_hits` 的状态 + `criteria[]` 的 required/hard/type + `profile` 的 design + flags 的 title_trap + `conflicts` 的 pending，按 CODEBOOK §1 的顺序重放五层，与记录的 `tier/decision` 比对；`D_excluded` 必须带 `exclusion_rule` |
| 4 | 计数恒等 | `keep+pending+exclude == records_total`；`unique_studies == records_total − Σ merged_count`；`doc_id` 唯一；`core_set` 长度 ≥ k、rank 升序、`cut_splits_tie` 时 `k_effective > k` |

四条全过输出 `{"result": "PASS", "failures": []}`。任一 FAIL 退出 1。

## 3. 为什么它独立

- 不复用 `run.py` 内部状态：引文从磁盘输入文件现场解析，分数从记录字段
  重算，分层从记录字段重放。
- 输入文件读不到、指针解析不到、字段不存在——都按 FAIL 记，不静默通过。
- 核验 1 对**两条路径一视同仁**：模型判读写入的引文同样要能在输入字段里找到，
  所以"闸门通过"与"recheck 通过"是两次互相独立的检查。闸门拒掉的引文不写进
  `criteria_hits`（降为 `unknown` 且 `quote=null`），因此 `quote_verification.failed`
  在判读路径同样恒为 0；被拒条数记在 `judgment_coverage.quotes_rejected`。
- 核验 3 只吃 `criteria_hits` 的状态，不关心状态来自 `judgment_source=model`
  还是 `script_fallback`：分层规则对两条路径是同一套，并因此可以重放。