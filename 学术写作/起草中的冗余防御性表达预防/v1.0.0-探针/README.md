# discussion-draft-prevent

起草讨论的探针骨架：读取研究记录和带来源状态的提纲，写出可继续编辑的讨论正文，并在 `/app/output/result.json` 落盘。

一条命令：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地夹具：

```bash
python3 scripts/run.py --input /path/to/input --work /path/to/work --output /path/to/output
```

依赖仅为 Python 3.8+ 标准库。

## 管线

1. 分类：按提纲声明的来源状态区分研究事实、设计边界/真实限制、阴性结果、待核实问题和未来建议。没有声明时，只有原文出现在研究记录里才按事实处理，否则按待核实处理。
2. 有界机械起草：事实、设计边界和阴性结果直接写进正文；待核实问题保持为未核实，不写成已经存在的缺陷；未来建议写成后续工作。不添加材料里没有的含糊设防。
3. 交付核验：写出 `discussion.md` 与 `result.json`；正文不另附来源表或自评表；若案例给出字数范围则核对并记录。证据定位为 `file:line`，放在 `result.json`，不放进正文表。
4. 契约预填：写入 `case_id`，并套用 `case.json` 中的 `output_contract`。不能确定的字段标 draft，不留 FILL。
5. 一条运行命令，见上。

## 约束

只使用给定材料，不联网。保留记录中的设计边界、阴性结果和真实限制。不把提纲里待核实的假设写成研究缺陷，也不补造材料没有的退让句。

本题 content 未给出 Harbor 挂载路径，也未附上 `common/output-requirements.md` 原文。本探针按第五期开荒对写作题的约定，使用 `/input/case.json`、`/input/task.md` 与 `/app/output/result.json`。

本骨架不声称已完成充分的文体打磨，因此结果多为 `partial` / 部分完成。
