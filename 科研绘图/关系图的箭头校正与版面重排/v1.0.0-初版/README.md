# relation-diagram-arrow-corrector

修正科研关系图（流程图 / 框架图 / 机制示意图）的连线与箭头方向，并按目标版面（横版 / 竖版）重排。
本技能只认输入给出的正确关系清单，不发现科学机制，也不擅自删节点、标签或关系。

## 怎么跑

```bash
python3 scripts/run.py
```

一条命令做完：解析 → 对账 → 修正 → 重排 → 渲染 → 核验 → 说明。默认读 `/input`，写 `/app/output`。

可选参数：`--input DIR --output DIR --work DIR`、`--orientation horizontal|vertical`、`--no-png`。

自检（用包内示例，不评测真实案例）：

```bash
python3 scripts/run.py --input examples/minimal --output /tmp/out --work /tmp/work
```

期望：`status: success`，6 节点 / 5 关系，`erk-|mek` 是抑制横杠箭头，方向为竖版，重叠 0。

## 输入

- `/input/case.json`：节点清单、关系清单（含方向与含义）、目标版面、输出契约、声明素材。
- `/input/task.md`：任务说明，可含 `A -> B [label]` 形式的关系行。
- 图稿素材：已有关系图图片、SVG、通路 XML/KGML、node-link JSON、节点/边 CSV、文本边表。

字段用别名读取（`nodes`/`objects`/`entities`，`relations`/`edges`/`arrows`，
`output_contract`/`outputContract`），因为每个案例的字段名不同。

## 输出 `/app/output`

| 文件 | 内容 |
| --- | --- |
| `<figure_id>.svg` | 修正并重排后的可编辑图，箭头按关系含义区分 |
| `<figure_id>.png` | 同一版面的预览（需要光栅后端） |
| `relations_report.json` | 声明关系 vs 图中实画关系、每条修正、全部核验项 |
| `modification_notes.json` / `.md` | 人可读的修改说明与保留项 |
| `result.json` | `case_id`、状态、产物清单、关系摘要、预填的输出契约 |
| `run_log.jsonl` | 逐事件日志 |

## 判断规则（要点）

1. **输入的关系清单是唯一真值。** 产出的边集合恰好等于声明集合，`direction: reverse` 靠交换 from/to 落实。
2. **每一处差异都点名。** `confirmed` / `reversed` / `retyped` / `missing` / `spurious` 五类，全写进报告与说明。
3. **含义决定箭头。** 激活→箭头，抑制→横杠（tee），普通→圆点，双向→两端都有头。
4. **重排无损。** 按最长路径分层并沿目标轴摆放；有界确定性避让（无随机数）；先收缩方框再考虑放大画布；案例声明的画布不覆盖；不删任何节点/标签/关系。
5. **核验是读回产物。** 独立读回器逐项比对声明关系（节点集、标签逐字、关系数、三元组、箭头存在性、重叠、出界、朝向、画布）。
6. **契约预填。** 有实测值的字段填满，无实测值留 `null` 并写明原因，绝不写 `<FILL>`。

## 版本

1.0.0 — 初版。对账 + 有界重排 + 读回核验 + 契约预填 + 一条命令。
