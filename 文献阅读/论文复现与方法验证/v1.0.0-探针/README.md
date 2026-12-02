# paper-repro-verify（探针骨架）

这是「论文复现与方法验证」的最小可运行探针。它只做一件事：在案例包里实际运行至多两份候选数值方法，对照论文给出的指标和事前容差，记录真实运行环境，并把缺失的原始仓库或数据登记下来，而不是默默跳过。

## 调用

官方安装路径是 `/skills/weekly-skill`：

```bash
python3 /skills/weekly-skill/scripts/run.py
```

本地夹具：

```bash
python3 scripts/run.py --input /path/to/input --work /path/to/work --output /path/to/output
```

依赖：Python 3 标准库。若输入含 PDF，可选使用已安装的 `pdftotext`；没有该工具时如实记录，不编造正文。

## 输出

主产物是 `/app/output/result.json`，必须带上 `case.json` 里 `output_contract` 的全部字段和 `case_id`。结果不全时 `status` 为 `partial`，并在 `uncertainty` 与 `reading_result.limits` 写明缺什么。

随包还写 `environment.json`、`comparison.json`、`reproduction_report.json`，便于复核。

## 适用与限制

- 适用：参数 / 代码 / 指标验算与差异归因。
- 不适用：把本骨架当成原作者代码、物理实验或全量 PMLB 复现。组织方合成试验按材料如实运行即可。
- 不预制正式案例答案。示例夹具只用于本地检查，不能冒充平台案例。
