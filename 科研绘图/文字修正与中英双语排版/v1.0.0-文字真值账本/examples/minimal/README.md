# 合成最小示例（非官方测试案例）

这是本地合成夹具，不是官方 G04-R01~R04。它用一张 1100×680 的英文流程图和
`terms.json` 检验“按确认词表转中文”的全链路。

- `case.json`：case_id、output_contract（figure.png / labels_check.json）
- `task.md`：合成任务说明，目标语言明确写为中文
- `capability_scope.json`、`font_rules.json`、`terms.json`：合成规格与词表
- `make_case.py`：运行时在临时目录生成 `original.png`；仓库里不存 PNG
- `run_example.py`：一条命令跑 inventory → build --terms → finish

```bash
python3 run_example.py --outdir /tmp/g04-v1-example
```

预期：`/tmp/g04-v1-example/output/` 下有 `figure.png`、`labels_check.json`、
`result.json`；6 个词表标签被替换，公式 `p < 0.05` 保持原样，编辑区外像素变化为 0。
