# 合成最小示例（非官方测试案例）

本目录用一张 1100×720 的合成图验证“排版与保真”：长标题两行、Data Input 节点中英双语两行、三个中文标签、阈值 `p < 0.05` 删除，箭头与图例在 protect 中。`plan.json` 写的是已确认文案和几何约束，不是术语规则。

- `case.json`、`task.md`、`font_rules.json`：合成契约和规格
- `plan.json`：确认的 old/new、lines、target_lines、slot、protect、min_font_size
- `make_case.py`：运行时在临时目录生成 `original.png`；仓库不存 PNG
- `run_example.py`：render → audit → finish 一条命令

```bash
python3 run_example.py --outdir /tmp/g04-v2-example
```

预期：`/tmp/g04-v2-example/output/` 下 `figure.png`、`labels_check.json`、`result.json`；`all_verified=true`，保护框改变像素 0，编辑区外改变像素 0。
