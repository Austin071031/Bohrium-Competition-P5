# 本地测试报告

测试环境：macOS arm64，Python 3.12.14；脚本仅使用 Python 标准库。所有科学数据均为明确标注的合成或构造数据。

| 测试 | 实际结果 | 证据 |
|---|---|---|
| 早期保存 | `prepare` 盘点 4 个输入文件，生成分析模板和合同完整 early partial | `outputs/synthetic-run/positive/work/analysis.template.json` |
| 合成正例 | `run=0`，12 个观察、4 条异常规则计算、2 个趋势复算、2 个原因候选，仅 T4/B2/ch4 被标记 | `outputs/synthetic-run/positive/output/result.json` |
| 定量复算 | T4 留一基线 n=3，中位数 14.0 mV，偏差 10.0 mV，稳健 z 约 67.449；T1 与 C1 差值分别为 3.0、2.0 mV | `anomaly_calculations.csv`、`provenance_audit.json` |
| 干净复验 | `verify=0`，7 个文本产物逐字节一致 | 实际 verify stdout |
| 来源负例 | 将 T4 来源期望值改为 99.0 后退出 2，报告实际值 24.0，结果 partial | `outputs/synthetic-run/negative/output/provenance_audit.json` |
| XLSX 锚点 | 独立构造 ZIP/XML 工作簿，读取 `Raw!B2=24.0`，锚点 pass | `_inbox/8354c69a-provenance-anomaly-audit/xlsx-test` 的实际测试输出 |

| Playground dry-run | CLI 0.1.61 打包 21 个技能文件；zip SHA-256 已核对，outputs/results 均与技能树逐字节一致 | 实际 dry-run 与逐文件比较结果 |

已回读正例 `result.json`、逐观察 CSV、Markdown 报告及负例审计。未测试正式平台案例，未声称平台分数或基础 Agent 增益；正式提交与 GitHub 推送在本测试文件定稿后执行。
