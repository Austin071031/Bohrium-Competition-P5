# export-spec-ledger

科研绘图 · 规范导出与文件检查（challenge-aa714625）的方向 A：把技术要求
配置当作唯一契约，按规范导出 TIFF/PDF/EPS，再用真实产物反测并生成可核对
的 `preflight.json` 与 `result.json`。本目录是可直接提交的 Skill 包。

## 怎样运行

入口 `export_artwork.py`，题面约定的调用：

```bash
python3 export_artwork.py <要求.json> <作图脚本.py> <输出目录>
```

作图画脚本需定义 `make_figure()` 并返回 matplotlib `Figure`。输出目录会生成
`file_name` 指定的图、`preflight.json`、`result.json`。输入目录未知时脚本会
按内容查找技术要求 JSON（含 `file_name`/尺寸/格式等键）和含
`make_figure` 的 `.py`，但这只是兜底。

## 文件分工

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | 入口说明与运行契约（英文） |
| `export_artwork.py` | 根入口，转发到 `scripts/pipeline.py` |
| `scripts/spec.py` | 容错读技术要求，记录每个值的 JSON pointer 与假设 |
| `scripts/plan.py` | 计算目标物理尺寸、像素尺寸、页面点数 |
| `scripts/render.py` | 载入图、字体回退、线宽、排版修复、按格式导出 |
| `scripts/inspect_artifact.py` | 对完成文件做实测（TIFF/PDF/EPS 解析器与可选渲染） |
| `scripts/preflight.py` | 生成 required/measured/pass 检查与 all_pass |
| `scripts/result.py` | 生成 output_contract 结果与状态 |
| `scripts/pipeline.py` | 一条命令的编排与异常降级 |
| `scripts/selftest.py` | 在本机跑合成示例并断言结果 |
| `references/` | 别名/单位、导出规则、preflight 字段说明 |
| `examples/minimal/` | 明确标注的合成示例（TIFF/PDF/EPS 三份要求） |

## 自检

```bash
python3 scripts/selftest.py
bash examples/minimal/run_example.sh /tmp/export-spec-ledger-example
```

自检只写临时目录，不修改本包。`examples/minimal` 全部是编造数据，不是官方
隐藏案例；本包不含测试结果文件、二进制图或任何凭据。

版本：1.0.0。变更见 `CHANGELOG.md`，题目说明见 `SUBMISSION.md`。
