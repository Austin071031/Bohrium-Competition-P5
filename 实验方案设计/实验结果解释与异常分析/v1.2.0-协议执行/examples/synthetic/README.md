# 合成最小示例

本目录所有读数、设备标识和事件均为**合成示例**，只验证接口与复算机制，不是正式测试案例、真实科研数据或预制答案。

## 输入

- `input/case.json`：合成 case ID 与示例输出合同。
- `input/task.md`：合成任务与指定异常规则。
- `input/measurements.csv`：12 个合成响应读数。
- `input/device_log.json`：1 个合成设备事件。
- `analysis.json`：依据上述合成输入编写的完整分析账。
- `broken_analysis.json`：仅把 T4 响应锚点期望值改为 99.0 的故意负例。

## 正例

在本 Skill 目录执行：

```bash
python3 scripts/provenance_audit.py prepare \
  --input examples/synthetic/input --work /tmp/provenance-work \
  --output /tmp/provenance-output
python3 scripts/source_profile.py \
  --input examples/synthetic/input --work /tmp/provenance-work \
  --output /tmp/provenance-output
python3 scripts/provenance_audit.py run \
  --input examples/synthetic/input --analysis examples/synthetic/analysis.json \
  --work /tmp/provenance-work --output /tmp/provenance-output
python3 scripts/provenance_audit.py verify \
  --input examples/synthetic/input --analysis examples/synthetic/analysis.json \
  --work /tmp/provenance-work --output /tmp/provenance-output
```

实际合成复算得到 4 条规则记录，只有 `T4_60` 被标记；留一法基线 $n=3$、中位数 14.0 mV、偏差 10.0 mV、稳健 z 约 67.449。两个趋势差值分别为 3.0 和 2.0 mV。数值仅属于合成输入。

`expected/` 保存真实运行生成并回读的 7 个核心文本产物，包括合同完整 `result.json`、覆盖对账、逐观察计算、原因矩阵、来源审计和哈希清单。`source_profile.json` 与 `trace_features.csv` 是附加批量剖面产物，不计入旧版 7 文件复验集合。

运行 `python3 scripts/selftest.py` 可复验源值错配、非定量状态、重复基线、配对差、覆盖不足、无异常、零 MAD 和构造 XLSX 等 23 项机制检查（含跨对象配对、交付投影、不可判定无异常、PDF 工作文本、197 轨迹规模与验证失败保护）。

## 负例

```bash
python3 scripts/provenance_audit.py run \
  --input examples/synthetic/input --analysis examples/synthetic/broken_analysis.json \
  --work /tmp/provenance-broken-work --output /tmp/provenance-broken-output
```

预期退出 2。`result.json` 为 `partial`，审计报告 `expected 99.0; actual '24.0'`；其他可用产物保留，不能手工把状态改回 complete。
