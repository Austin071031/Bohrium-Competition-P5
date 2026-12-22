# 本地测试报告

测试环境：macOS arm64，Python 3.12.14。核心审计仅依赖标准库。协议执行器动态加载任务指定的估计器类；本机没有 scikit-learn，隔离安装超时后未继续重试，因此协议数值测试使用临时手写、可手算的分类器，不代表正式 Iris 估计器。

| 测试 | 实际结果 |
|---|---|
| 原有审计回归 | `selftest=PASS`、`checks=23`；包括 197 轨迹、XLSX、配对条件、交付投影、不可判定无异常和验证失败保护 |
| 显式协议执行 | 5 个 split×2 个估计器实际 fit/predict，生成 20 行逐样本预测、10 行分数和 5 个同划分配对差 |
| 独立数值核对 | 阈值估计器五对 accuracy 均 1.0；常数估计器为 1.0、1.0、1.0、0.0、0.0；配对差与手工结果一致 |
| 非法索引 | 重复测试 ID、训练/测试重叠均抛出明确错误，不生成有效结果 |
| 派生分数绑定 | `work_csv_cell` 合法值通过；将生成表 accuracy 篡改为 0.25 后审计拒绝 |
| 确定性 | 同工作目录重跑 predictions/scores/fragment/manifest 逐字节一致；跨目录 predictions/scores 一致 |
| 主分析集成 | fragment 按 ID 追加合并，保留原覆盖和趋势；`run=0`、`result.status=complete`；`verify=0`，7 个核心文本产物一致 |
| 协议完整性 | 仅保留 2 个分数、删除配对但保留 coverage=10 的分析被拒绝；必须实际存在 10 个唯一组合和 5 个唯一 split 配对 |
| 当前配置篡改 | 成功运行后把估计器类改为不存在模块，verify 重跑失败并退出 2，原 complete result 字节不变；恢复配置后复验通过 |
| 协议独立重跑 | verify 在独立工作目录重新 fit/predict，并比较 predictions/scores；确定性手写估计器重跑一致 |
| 干净输出复验 | verify 在原授权工作目录读取生成表，在独立临时输出目录重算，不覆盖原结果 |

`python3 scripts/iris_protocol_selftest.py` 输出 `protocol_selftest=PASS`、`integrated_run_verify=complete/pass`、`omitted_scores_pairs=rejected`、`changed_current_config=rejected`。测试数据和估计器均为临时构造，不是组织方正式案例。

尚未测试正式三案例、任务指定估计器库或平台得分；未声称本版本排名。父版 attempt 175829 已得分 79.0、rank 2，本版本是最后一次提分候选，新增验证集中于固定 Iris 案例的显式协议执行与独立复算。
