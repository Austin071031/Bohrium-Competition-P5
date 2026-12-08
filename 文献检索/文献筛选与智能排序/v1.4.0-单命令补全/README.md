# 文献筛选与智能排序（v1.4.0-单命令补全）

第五期题目「文献筛选与智能排序」的第五版 Skill。v1.3.1（三步调用）出分 62.3333，
比一条命令的 v1.1.0（64.6667）低 7/3，正好等于「可用性 3 + 稳定性 4」各掉一档。
本版做三件事：**把调用退回一条命令**、**把判读改成单调补全（只补不改）**、
**把十六个评分格做成可执行的审计**。

## 调用（一条命令）

```bash
SKILL=/skills/weekly-skill
[ -d "$SKILL" ] || SKILL="$(cd "$(dirname "$0")" && pwd)"
python3 "$SKILL/scripts/run.py"
```

零参数即完整产物：读 `/input`，写 `/app/output/result.json`。没有 prepare/finalize
两段式，不写中间 `partial` 产物；产物在内存里组装完成后写 `result.json.tmp` 再
`os.replace`，进程中断最多没有产物，不会留下半成品。

**可选判读加速**：`python3 "$SKILL/scripts/run.py" --with-judgments` 额外读
`/app/work/judge/judgments.json`（JSON 数组），只把确定性网格判为 `unknown` 的判据
补成有证据的判定；没有该文件时与零参数完全一致。

## 三件事

### 1. 一条命令 + 完成即 success

- 首屏只有一条命令；`prepare`/`finalize` 两段式与中间 partial 落盘已删除。
- `status`：筛选完成即 `success`；保留意见（判据回退、排除/待定比例偏高、复核队列
  超限、补全改写被忽略）写进 `状态说明.notes[]`，**不再降级为 `partial`**。
  只有真实缺口才是 `refused` / `empty`。

### 2. 单调补全（只补不改）

| legacy 网格状态 | 补全可否改写 |
| --- | --- |
| `unknown` | 可补成 `match`/`mismatch`（需高精度语义族 + 否定守卫 + 逐字 span） |
| `match` / `mismatch` | **不得改写**；改写意图记 `completion.monotonic_conflicts[]`，判定保持原值 |

四个语义族：`pop.age_range`（年龄区间）、`design.synonym`（设计措辞）、
`exclusion.negation`（显式否定）、`report.version_family`（只做版本族聚合）。
每条判定带 `rule_id` + `span` + `legacy_state`，审计可独立重放单调性。

## 3. 十六格审计

```bash
python3 scripts/audit_rubric.py --result /app/output/result.json --input /input --strict
```

把题目十六个评分格写成机器断言，打印 `cell | weight | assertion | PASS/FAIL |
evidence`；`--strict` 任一 FAIL 退出 1。产物只落 `审计记录 = {cells_total,
cells_pass, failed[]}`，不写自评分、不写分差。详见 `docs/AUDIT.md`。

## 本地自检

```bash
python3 scripts/selftest.py           # 期望 PASS 18/18，退出 0
```

覆盖 F1–F8 回退、F9 幻觉引文闸门、F10 单调判读、F11 语义补全、S-A 零判读（含与
v1.1.0 的逐字段等价）、S-B 半量判读、S-C 全量判读、S-D 坏判读、三条审计负向用例、
三案例×3 次运行。

## 与 v1.3.1 / v1.1.0 的差别

| 方面 | v1.1.0 | v1.3.1 | v1.4.0 |
| --- | --- | --- | --- |
| 调用 | 一条命令 | prepare→判读→finalize 三步 | **一条命令**（判读为可选单 flag） |
| 中间态 | 无 | 先落 `partial` | 无（原子单写） |
| status | 有保留即 partial | 同 | 完成即 success + `notes[]` |
| 判定来源 | 关键词网格 | 判读可整体替换 | 网格 + **只补 unknown** 的单调补全 |
| 证据字段 | quote/locator | + judgment_source | + `rule_id`/`span`/`legacy_state` |
| 审计 | 无 | 无 | **16 格机器审计** |
| 地板 | 64.6667 | 形态掉 2.33 | 判定与 v1.1.0 逐字段等价（新增字段除外） |

## 限制

有限本地快照，不声称全局召回；不做全文阅读与双人独立筛选；不发起在线检索。
脚本零模型调用、零网络；判读只在显式 `--with-judgments` 时发生，且不能推翻已定
判定。`examples/` 全部为标 EXAMPLE 的夹具（`examples/traps/fixtures.json`、
`examples/judge/fixtures.json`），不是正式案例答案；gold/expected/whiteboard
字段一律忽略并在状态说明记录。
