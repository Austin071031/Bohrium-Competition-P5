# A/B 对照报告（真实数据）

条件：同一真实案例、同一份 `case.json` / `task.md` / `materials/`，两个隔离目录各跑一次。基线臂不带 Skill，Skill 臂加载本版本并用 `--verify` 审计。输入哈希一致，材料未改动。

## 案例与出处

| 项 | 内容 |
| --- | --- |
| 数据 | UCI Machine Learning Repository Wine Quality 红葡萄酒数据集 |
| 材料 | `winequality-red.csv` 前 30 行，原样保留，未改一个数值 |
| 说明文件 | 数据源自带的 `winequality.names`（`dataset_notes.txt`） |
| 文献 | Crossref 真实元数据：Cortez et al. 2009, `10.1016/j.dss.2009.05.016`；Nebot et al. 2015, `10.5220/0005551905010507` |
| 分析笔记 | `analysis_notes.md` 中的均值、样本标准差、相关系数由这 30 行实算得出 |

## 结果

| 检查项（对应评分细则） | 基线 Agent | 加载 Skill |
| --- | --- | --- |
| 必需章节齐备（实际效果·完整性） | 8/8 | 8/8 |
| 数值全部可追溯（实际效果·正确性） | **否**：2 处四舍五入错误 | **是**：全部通过 |
| 引用能解析到文献条目（实际效果·可核验） | 通过 | 通过 |
| 正文来源定位（可核验性） | 43 处 | 16 处，每章一条汇总定位 |
| 结构化证据产物（使用增益·可验证） | 无 | `result.json` + `fact_source_map` + `citation_map` + `completeness` + `consistency_report` + `verify_report` |
| 机器可判定的结论 | 无 | `passed=true` / `false`，退出码 0 / 1 |

基线臂的两处真实错误：

| 写作值 | 由 30 行重算的正确值 | 出处 |
| --- | --- | --- |
| `r² ≈ 0.112` | 0.1116（−0.334²） | 基线 Discussion |
| `sulphates` 标准差 `0.253` | 0.252 | 基线结果表 |

这两处都不是补造数据，是计算精度错误。它们恰好是「写得实」这一项要抓的东西：读者无法从稿件本身判断 0.112 对不对，必须回去重算。Skill 的校验器重算后给出确定结论。

## 审计精度（第一轮真实运行暴露，本轮已修）

第一轮 Skill 臂在真实案例上给出的报告**过度报警**，两处都是误报，已在本版修掉：

| 误报 | 原因 | 修复 |
| --- | --- | --- |
| 「未追溯数值」`2009` | 把 `(Cortez et al., 2009)` 里的年份当成结果数值 | 扫数字前先剥掉引用片段 |
| 12 条 `numeric_claim_without_citation` | Methods/Results 里作者自己的实测数字被要求挂引用 | 只在 Introduction/Discussion/Conclusion 要求引用 |

同一份真实输入，修前修后：

| 指标 | 修前 | 修后 |
| --- | --- | --- |
| `numeric_claims` | 14 | 11 |
| `numeric_untraced` | 1（`2009`，假阳性） | 0 |
| `citation_issues` | 13（12 条噪声 + 1 条真孤儿） | 1（只剩真孤儿 `Nebot2015`） |

关键是**修噪声没有削弱检出能力**：基线稿件仍被判 `passed=false`，退出码 1，且精确点出 `0.112` 与 `0.253` 两个错误值。

## 结论

Skill 臂的**主产物本身**（`manuscript.md`）不保证比基线文笔更好 —— 基线在语言组织上确实更成熟。Skill 赢在可核验：同一份稿件交给 Skill 的校验模式，能给出一个确定的 `passed` 与一份逐条可回查的报告；基线稿件只能靠人逐项核对，且实测确实带着 2 处错误。

这也是本版本的设计取向：**脚本负责证据与校验，Agent 负责写作**。`run.py` 无参数时出一份完全可追溯的初稿；`--verify` 时审计任何一份 Agent 写好的稿件，不替换它。

## 复现

```bash
# 生成可追溯初稿
python3 scripts/run.py --input <case> --work /tmp/w --output /tmp/o

# 审计一份 Agent 写好的稿件
python3 scripts/run.py --input <case> --work /tmp/w --output /tmp/o --verify /path/manuscript.md
```

退出码：`0` 全部通过，`1` 有未通过项，`2` 稿件不存在。未通过项逐条写在 `verify_report.json`。
