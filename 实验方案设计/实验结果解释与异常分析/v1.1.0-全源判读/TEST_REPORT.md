# 本地测试报告

测试环境：macOS arm64，Python 3.12.14。核心运行仅依赖 Python 标准库；MAT 内容只在环境已有 SciPy 或 h5py 时由真实阅读器提取，否则保留未读限制。所有科学数据均为明确标注的合成或构造数据。

| 测试 | 实际结果 | 证据 |
|---|---|---|
| 早期保存与批量剖面 | `prepare` 盘点 4 个输入并保存合同完整 early partial；`profile` 解析 1 个 CSV，生成 3 行候选轨迹特征 | 实际命令 stdout、`source_profile.json`、`trace_features.csv` |
| 合成正例 | `run=0`，12 个观察、1 条覆盖对账、4 条异常规则计算、2 个趋势复算、2 个原因候选，仅 T4/B2/ch4 被标记 | `examples/synthetic/expected/result.json` |
| 定量复算 | T4 留一基线 n=3，中位数 14.0 mV，偏差 10.0 mV，稳健 z 约 67.449；T1 与 C1 差值分别为 3.0、2.0 mV | `anomaly_calculations.csv`、`provenance_audit.json` |
| 干净复验 | `verify=0`，7 个核心文本产物逐字节一致；指定不存在的新工作目录也能复验 | 实际 verify stdout、selftest `verify-recovery` |
| 来源负例 | 将 T4 来源期望值改为 99.0 后退出 2，报告实际值 24.0，结果 partial | 实际负例运行输出 |
| 来源值绑定 | 保留正确锚点但把观察值改为 25.0，审计拒绝；派生值必须另写推导 | selftest `value-mismatch` |
| 统计边界 | 非 measured 基线/趋势、重复基线、错误配对差、错误覆盖和错误零 MAD 阈值均被拒绝 | selftest 对应变异用例 |
| 合法特殊结论 | 正确配对复算、完整检查无异常、零 MAD 绝对阈值均通过；有无异常但仍有复算异常时拒绝 | selftest `paired-valid`、`none-detected-valid`、`zero-mad-valid` |
| 原因链 | 原因与复核步骤单向断链被拒绝 | selftest `cross-link` |
| XLSX | 构造 ZIP/XML 工作簿，读取 6 个缓存非空单元格和 1 个公式；`Raw!B3=25.0` 锚点通过，导出同时保留 `B2*2` 与缓存 25.0 | selftest `xlsx-profile` |
| 197 轨迹规模 | 构造 197 个 CSV，197/197 解析、197 行候选轨迹特征、0 失败 | selftest `trace-profile-197` |
| 验证失败保护 | 缺失分析文件使 verify 退出 2，但原 complete `result.json` 字节不变 | selftest `verify-recovery` |
| Playground dry-run | CLI 0.1.61 打包 23 个技能文件，`outputs/`、`results/` 与源树逐字节一致；从 zip 解出后 selftest 仍 17/17 通过 | 实际 dry-run、zip 比较与隔离运行输出 |

`python3 scripts/selftest.py` 最终输出 `selftest=PASS`、`checks=17`；包含 197 轨迹规模的整组检查在本机约 0.71 秒完成。已回读正例 `result.json`、逐观察 CSV、Markdown 报告、来源剖面和负例审计。

未测试组织方正式隐藏案例，未声称本版本平台分数或基础 Agent 增益。父版上游方向 attempt 174304 的 70.3333 是历史平台结果，不是本版本得分；本版本正式效果由平台固定三案例运行评价。
