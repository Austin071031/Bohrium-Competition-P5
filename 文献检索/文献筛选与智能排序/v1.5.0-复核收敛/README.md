# 文献筛选与智能排序（v1.5.0-复核收敛）

第五期题目「文献筛选与智能排序」的第六版 Skill。**基线是 v1.1.0-判据分层**
（本题最高终分 64.6667），整份复制后只改复核队列一处：把"把不确定的都丢进待定区"
改成"只留会改变结论的条目"（v1.5.0 复核分诊，见 `docs/METHOD.md` §11）。
分层、打分、排序、去重、冲突、稳定性、`recheck` 与 v1.1.0 逐字节一致。

v1.1.0 原文说明：将 v1.0.0-探针的"标题加权
词面重叠"排序器替换为**三值判据网格 + 结构化文献画像 + 硬闸门分层 + 稳定性
审计**：每条判据对每条候选输出 match/mismatch/unknown 与原文引文，五层标签
（核心证据/方法参考/背景资料/待定/排除），分层优先的可复算排序，版本族合并
与冲突裁定，四组权重扰动下的稳定性检查，以及独立复核 `recheck.py`。

## 调用

```bash
SKILL=/skills/weekly-skill
# 若该路径不存在，则 SKILL 取本 README / SKILL.md 所在目录
python3 "$SKILL/scripts/run.py"
```

输入：`/input/case.json`、`/input/task.md` 及它们引用的材料。工作目录：
`/app/work`。主产物：`/app/output/result.json`。

本地自检（8 个失效模式夹具）：

```bash
python3 scripts/selftest.py          # 期望输出 PASS 8/8，退出码 0
python3 scripts/recheck.py --result /tmp/o/result.json --input <输入目录>
```

## v1.5.0 改了什么（只一处）

- 复核队列先收集 v1.1.0 的五个信号，再对每条候选做**敏感性试算**：把纳入型
  `unknown` 判据逐条临时改成 `match` / `mismatch`，在副本上用 `tier.assign_tier`
  与 `rank` 的纯函数重算层、分数与 core 归属。
- 只有会改变 **core 归属 / 层 / 排除状态** 的条目录入 `review_queue`，并带
  `impact` 与 `impact_detail`；其余就地裁定，写入
  `review_effort.resolved_by_rule`（含 `rule` 与 `confidence`，不给数字分）。
- 排序从 `reason_code` 字母序改为后果优先：`core_flip` → `tier_flip` →
  `exclusion_flip` → 工时 → `doc_id`。
- `review_effort` 新增 `candidates_total / impact_breakdown / resolved_by_rule /
  flips_queued / flips_total / queue_share / method`（`flips_queued` 恒等于
  `flips_total`：不丢弃任何会改变结论的条目）。
- 分层与判定不变：同一输入下 `candidates` 的 `decision / tier / score / rank /
  criteria_hits` 与 v1.1.0 逐字段相同。

## 方法一句话

判据先行（从标注标准/inclusion/exclusion/scope 抽取编号判据）→ 每条记录抽
六槽画像 → 三值匹配并写引文 → 硬闸门五层分层 → 分层优先排序（k、平局、core
set）→ 版本族去重 → 冲突裁定 → 四变体稳定性审计 → 复核队列。详见
`docs/METHOD.md`、`docs/CODEBOOK.md`。

## 与 v1.0.0 的差别

| 方面 | v1.0.0-探针 | v1.1.0-判据分层 |
| --- | --- | --- |
| 相关性 | 标题词面重叠权重最高 | 三值判据网格，标题命中无摘要佐证记 unknown/`title_trap` |
| 分层 | keep/pending/exclude 三分类 | 五层 A/B/C/E/D，硬排除只认 E 类判据 |
| 排序 | 单一词面分 | 分层优先 + 可分解分数（coverage/evidence/design/recency/metadata） |
| 去重 | DOI/标题+作者+年份 | 四种关系：duplicate/preprint_published/variant/companion 分开处理 |
| 可验证 | 公式文字 | 每条判定带判据编号+引文；`recheck.py` 逐条复算；两跑字节一致 |
| 冲突 | 只记待定 | 按证据裁定或升级人工，写 `conflicts[]` |
| 稳定性 | 无 | 四变体扰动，fragile 进复核队列 |

## 限制

有限本地快照，不声称全局召回；不做全文阅读与双人独立筛选；不发起在线检索。
`examples/` 全部为 EXAMPLE 夹具，不是正式案例答案。标注为"合成重复/冲突
意见"的输入按输入夹具处理，不当作标准答案；gold/expected/whiteboard 字段
一律忽略并在状态说明记录。