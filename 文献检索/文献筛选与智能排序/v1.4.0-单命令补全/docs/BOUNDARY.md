# 边界（BOUNDARY.md）

本 Skill 的价值主张是"可审计的判据与证据"，不是模型规模或覆盖率。以下每条
对照给一行**可在本快照复算**的数字（可判定项数 / 需人工项数 / 引文已验证
比例），不写分差、不写"更强"。

复算命令（任意一个本地夹具或合成骨架）：

```bash
python3 scripts/run.py  --input <input_dir> --work /tmp/w --output /tmp/o
python3 scripts/recheck.py --result /tmp/o/result.json --input <input_dir>
python3 scripts/contrast.py --input <input_dir> --result /tmp/o/result.json --out /tmp/contrast.json
```

以本地合成骨架 `synth-quality-001`（9 条合成记录）为示例快照，数字均来自
该快照的 `result.json`：

## 1. 相对基础 Agent 的关键词排序

基础 Agent 能给出顺序，但不能给出判据编号、三值状态、弃权、版本族与稳定性。

| 数字 | 本快照 | 来源字段 |
| --- | --- | --- |
| 可判定项数（有摘要的条目数） | 8 / 9 | `summary.with_abstract` |
| 需人工项数（待定数） | 5 / 9 | `summary.pending` |
| 引文已验证比例 | 54/54 = 1.0（0 failed） | `quote_verification.verified/checked` |
| 标题陷阱在 B0 top-10 / B1 top-k | 1 / 0 | `contrast.title_traps` |
| 每条 match/mismatch 的判据编号+引文 | 全量 | `candidates[].criteria_hits[]` |

## 2. 相对 PRISMA 系统综述

PRISMA 要求双人独立筛选、全文阅读、数据库检索与全局召回；本 Skill **不做**
这些。它只做有限本地快照的全记录初筛。

| 能力 | 本 Skill | 来源字段 |
| --- | --- | --- |
| 全记录初筛 | 是（含损坏记录与空集） | `counts.records_total`、`状态说明.record_errors` |
| 双人独立筛选 | 否（只能裁定输入里已有的意见分歧） | `证据记录.conflicts` |
| 全文阅读 | 否（只读标题/摘要/元数据抽出槽） | `profile`、`limits` |
| 数据库接入 / 全局召回 | 否 | `limits`、`状态说明.limits` |

## 3. 相对商业筛选工具

无专有相关性模型、无引文网络、无在线更新；优势是可审计的判据与证据。

| 数字 | 本快照 | 来源字段 |
| --- | --- | --- |
| 标签分层数 | 5（A/B/C/E/D） | `candidates[].tier` |
| 每条的引文定位 | JSON 指针 + chars 区间 | `criteria_hits[].locator` |
| 两跑一致性 | 字节一致（selftest 断言） | `scripts/selftest.py` |
| 稳定性四变体 | checked=36, fragile=4（本快照） | `stability_checks` |

## 4. 模型判读 vs 关键词网格 vs 基础 Agent 直读

本版把"读和引"交给评测 Agent，脚本做引文闸门、分层、打分、去重、稳定性。三者的
边界给成可复算计数（同一输入快照，`证据记录.contrast.b2_model`），不写分差：

| 数字 | 关键词网格（B1 / 回退） | 判读入环（B2） | 来源字段 |
| --- | --- | --- | --- |
| 每条判据的语义状态 | 词面重合 + 否定窗口 + 画像互斥 | 模型读摘要后逐条给出 | `criteria_hits[].state`、`judgment_source` |
| 病句/改写引文能否进产物 | 不适用（引文由脚本截取） | 不能：闸门拒掉后降 unknown | `judgment_coverage.quotes_rejected`、`evidence_flags` |
| 隐含人群/方法学措辞 | 判 unknown 或错判 | 按语义给 match/mismatch | `contrast.b2_model.flips_vs_keyword` |
| 缺摘要的记录 | 全部 unknown（题面纪律） | 同样全部 unknown（闸门要求摘要证据） | `状态说明.missing_metadata` |
| 层、分数、k、平局 | 脚本确定性计算 | **同一套脚本确定性计算** | `ranking_rules`、`score_parts` |
| 判读缺失时 | 就是产物本身 | 逐条回退到本列，`judgment_source=script_fallback` | `judgment_coverage`、`状态说明.judgment_fallbacks` |

基础 Agent 直读摘要**能**给出语义相关性，但给不出判据编号、三值状态、逐条引文、
版本族、稳定性与独立复核；本版用这些结构化约束把它的语义判断变得可复核、可复算。

---

以上各行的复算流程：跑 `run.py` → 读 `summary`/`stability_checks`/`contrast`
→ 跑 `recheck.py`（PASS）→ 跑 `selftest.py`（PASS 10/10）。

---

## 5. 本地对照方法与可复算计数（并入自 CONTRAST.md）

对照是**本地自建**，不是平台白板；不做准确率声明，不做"预计得分"。

## 复跑命令

```bash
# 任意输入目录（夹具或合成骨架）：
python3 scripts/run.py --input <input_dir> --work /tmp/w --output /tmp/o
python3 scripts/contrast.py --input <input_dir> --result /tmp/o/result.json --out /tmp/contrast.json
# 计数也已内联进 result.json 的 证据记录.contrast（评审只读 result.json 即可）：
python3 scripts/recheck.py --result /tmp/o/result.json --input <input_dir>
```

## 三种策略

| 策略 | 定义 |
| --- | --- |
| B0 父版策略 | 标题词面重叠×2 + 摘要重叠×1；重叠 ≥0.6 keep、≥0.3 pending、其余 exclude；仅精确键去重（DOI/标题键） |
| B1 本版确定性网格 | METHODS.md §1–§9 全流程（三值网格+画像+分层+稳定性），即 `judgment_source=script_fallback` 的关键词路径 |
| B2 判读入环 | 同一网格，但判据状态由评测 Agent 读摘要给出并逐条过引文闸门；未判读的记录等于 B1 |

`contrast.b2_model` 只统计**有判读的那些记录**上 B2 与 B1 的判定差异：

```json
{"records_with_judgment": 1,
 "flips_vs_keyword": {"same": 0, "changed": 1,
                      "pairs": [{"doc_id": "f1-001", "keyword": "pending", "model": "keep"}]},
 "decisions_model": {...}, "decisions_keyword": {...},
 "note": "B2 = quote-gated Agent judgment, B1 = deterministic keyword grid on the same records; counts only, no accuracy claim."}
```

没有判读时 `records_with_judgment=0`、`changed=0`，B2 与 B1 相同——这条本身就
是回退等价性的一个可复算信号（`selftest.py` 对 8 个夹具断言它）。

## 一张表（本地合成骨架 synth-quality-001，9 条合成记录）

| 计数 | B0 | B1 | 说明 |
| --- | --- | --- | --- |
| 标题陷阱进入 top-k | 1（第 4 位） | 0 | b0_top10=[q-c1-pre,q-c1,q-conf,q-trap,…]，q-trap 靠标题词面排第 4；B1 判 title_trap 移出 top-5 |
| 判定翻转（keep→pending / keep→exclude） | — | 1 / 1 | `decision_flips` |
| top-k jaccard | — | 0.556 | b0 top10 vs b1 topk（k=5） |
| 重复合并（merged / companion） | 0 / 0 | 1 / 1 | B1 识别预印本/正式版与同一研究多篇报道 |
| 引文覆盖（已验证引文记录占比） | 0.0 | 1.0 | B1 每条 match/mismatch 都带校验过的原文引文 |
| 人工复核条目 | 9 | 5 | B1 把人工需要看的条目压到待定+脆弱集合 |

## 数字怎么来

`contrast.py` 只读同一批输入，分别跑 B0（纯词面重叠）与 B1（全流程），输出
可复算计数；B2 的计数由 `run.py` 从判读路径与关键词路径的判定映射算出，随
`result.json` 一起落地。没有任何预期答案参与；标注标准存在时才在对应字段声明
一致率，本模块不做该声明。

---

## 6. 单调补全的三列对照（可复算）

v1.4.0 在确定性网格之上加了一层**只补不改**的语义补全。三列对照写在产物的
`证据记录.contrast.b1_completion` 里，全部是计数，不写分差：

| 列 | 含义 | 字段 |
| --- | --- | --- |
| B0 | 父版词面重叠排序 | `contrast.b0_top10` |
| B1 | 本版确定性三值网格（回退路径，等于 v1.1.0 的判定） | `contrast.b1_topk` |
| B2 | 可选 Agent 判读（单调合并，只补 unknown） | `contrast.b2_model` |
| B1+ | 单调补全（确定性语义族 + 判读，均只补 unknown） | `contrast.b1_completion` |

`b1_completion` 的字段与复算方式：

```json
{"records_total": 2,
 "records_with_completion": 1,
 "unknown_before": 8,
 "unknown_after": 5,
 "changed": 3,
 "by_family": {"pop.age_range": 2, "design.synonym": 1,
               "exclusion.negation": 0},
 "note": "B1 = deterministic grid, B1+ = monotonic unknown-fill on top of B1; counts only, no accuracy claim."}
```

四个语义族的命中计数在 `证据记录.completion.family_hits`：
`pop.age_range`、`design.synonym`、`exclusion.negation`、`report.version_family`
（最后一族只做版本族聚合，不改判定）。**判定只会从 `unknown` 变成
`match`/`mismatch`，不会反向**——这一条由 `审计记录` 的第 2 格与
`completion.monotonic_conflicts` 双重复核。

复算命令：

```bash
python3 scripts/run.py --input <输入目录> --work /tmp/w --output /tmp/o
python3 scripts/audit_rubric.py --result /tmp/o/result.json --input <输入目录> --strict
```

`unknown_before` 取 legacy 网格的 unknown 总数，`unknown_after` 取最终产物里的
unknown 总数；两者之差必须等于 `changed`（`AUDIT.md` 第 5、6 格）。
