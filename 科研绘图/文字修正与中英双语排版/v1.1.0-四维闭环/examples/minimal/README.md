# 合成最小示例（非官方测试案例）

这是本地合成夹具，不是官方 G04-R01~R04。它用一张 1100×680 的英文流程图和
`terms.json` 检验“按确认词表转中英双语”的全链路：中文主行 + 英文副行，副行
0.86，逐行选字库，`min_font_size=16`。

- `case.json`：case_id、output_contract（figure.png / labels_check.json）
- `task.md`：合成任务说明，目标语言明确写为中英双语
- `capability_scope.json`、`font_rules.json`、`terms.json`：合成规格、双语顺序/字号与词表
- `make_case.py`：运行时在临时目录生成 `original.png`；仓库里不存 PNG
- `run_example.py`：一条命令跑 inventory → build --terms --language bilingual → finish

```bash
python3 run_example.py --outdir /tmp/g04-v1-example
```

预期：`/tmp/g04-v1-example/output/` 下有 `figure.png`、`labels_check.json`、
`result.json`；6 个词表标签被替换为双语两行，公式 `p < 0.05` 保持原样，编辑区外
像素变化为 0，`all_verified=true`。
