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

以上各行的复算流程：跑 `run.py` → 读 `summary`/`stability_checks`/`contrast`
→ 跑 `recheck.py`（PASS）→ 跑 `selftest.py`（PASS 8/8）。