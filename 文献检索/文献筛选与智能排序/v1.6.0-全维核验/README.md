# 文献筛选与智能排序（v1.6.0-全维核验）

第五期题目「文献筛选与智能排序」的 Skill，父版 v1.1.0-判据分层（64.6667）。
**三值判据网格 + 结构化文献画像 + 硬闸门分层 + 稳定性审计**：每条判据对每条候选输出 match/mismatch/unknown 与原文引文，五层标签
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

## 方法一句话

判据先行（从标注标准/inclusion/exclusion/scope 抽取编号判据）→ 每条记录抽
六槽画像 → 三值匹配并写引文 → 硬闸门五层分层 → 分层优先排序（k、平局、core
set）→ 版本族去重 → 冲突裁定 → 四变体稳定性审计 → 复核队列。详见
`docs/METHOD.md`、`docs/CODEBOOK.md`。

## 与 v1.1.0 的差别（v1.6.0）

| 方面 | v1.1.0 | v1.6.0 |
| --- | --- | --- |
| 短词匹配 | `rat` 命中 `ratio`，动物研究误判 | ≤6 字符 ASCII 词按词边界匹配 |
| 否定范围 | 90–120 字符回看，`absence` 误否后文 | 24 字符短窗 + 词边界 |
| 设计判定 | 摘要里的 `randomized trials` 可能压过标题 `Review` | 标题 design 标记优先 |
| 判据来源 | 检索范围也扩成 required 判据 | 只来自入选标准与研究问题 |
| 数值阈值 | 同数字即视为命中 | `EF <= 40%` vs `more than 40%` 记 mismatch 并附句 |
| 研究计数 | companion 不参与计数，二次分析虚增研究数 | 共享试验号/主试验缩写的二次分析算同一研究单元 |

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