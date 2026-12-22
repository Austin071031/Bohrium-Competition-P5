# 实验结果判读与异常归因

- case_id：`synthetic-provenance-001`
- status：`complete`

本报告仅陈述输入分析及其复算结果；来源定位与不确定性见 `result.json` 和 `provenance_audit.json`。

## 结果趋势

- **trend_treatment_T1**：{"deltas": [3.0], "id": "trend_treatment_T1", "observation_ids": ["T1_0", "T1_60"], "statement": "T1 的合成响应从 0 到 60 min 增加 3.0 mV。"}
- **trend_control_C1**：{"deltas": [2.0], "id": "trend_control_C1", "observation_ids": ["C1_0", "C1_60"], "statement": "C1 的合成响应从 0 到 60 min 增加 2.0 mV，用作时间对照。"}

## 异常点

- **anomaly_T4_60**：{"batch": "B2", "channel": "ch4", "deviation": 10.0, "entity": "T4", "id": "anomaly_T4_60", "interpretation": "相对于其余三个 60 min 处理读数的留一法中位数，T4 偏高；这是合成规则下的统计异常，不等于已确定设备因果。", "observation_id": "T4_60", "robust_z": 67.44897501960817, "rule_id": "R_TREATED_60", "threshold": 3.5, "unit": "mV"}

## 可能原因

- **C_DEVICE_CH4**：{"causal_scope": "association", "falsification_test": "交换 T4 与 T1 的通道后，检查异常是否随通道迁移。", "id": "C_DEVICE_CH4", "rank": 1, "status": "supported", "verification_step_ids": ["V_LOG", "V_RAW"]}
- **C_BATCH_B2**：{"causal_scope": "hypothesis", "falsification_test": "使用同一样本的新试剂批次独立复测，并保留 B2 对照。", "id": "C_BATCH_B2", "rank": 2, "status": "weakened", "verification_step_ids": ["V_BATCH"]}

## 复核步骤

- **V_LOG**：{"action": "核对 device_log.json 的 events[0] 时间、样本、批次与通道，并回查设备原始事件导出。", "cause_ids": ["C_DEVICE_CH4"], "expected_disambiguation": "确认事件是否与 T4/ch4 精确对应，而非仅同设备共时。", "id": "V_LOG", "target": "device_log.json#/events/0"}
- **V_RAW**：{"action": "复核 measurements.csv 第 13 行样本、通道和响应列，排除转录或列映射错误。", "cause_ids": ["C_DEVICE_CH4"], "expected_disambiguation": "区分真实读数异常与表格录入异常。", "id": "V_RAW", "target": "measurements.csv row 13"}
- **V_BATCH**：{"action": "比较 B2 的 T1、T2、T3 与 T4 的样本制备和通道记录。", "cause_ids": ["C_BATCH_B2"], "expected_disambiguation": "检验异常是否覆盖整个批次或仅限于单个对象。", "id": "V_BATCH", "target": "measurements.csv rows 6-13"}

## 后续实验建议

- **E_CHANNEL_SWAP**：{"cause_ids": ["C_DEVICE_CH4"], "change": "交换 T4 与 T1 的测量通道，其他参数保持不变。", "controls": ["保留 C1/C2 时间对照", "保留原通道的短时空白读数"], "decision_rule": "异常随通道迁移支持设备/通道候选；异常留在样本支持样本候选；两者均未复现则将原异常列为未复现。", "id": "E_CHANNEL_SWAP", "readouts": ["response_mV", "通道事件日志"], "replicates": 3, "replication_unit": "独立样本制备", "risk": "交换通道时改变样本位置或线缆配置会引入新混杂，需记录映射。", "time_cost": "合成计划估计：准备 30 min，测量 45 min。"}

## 假设、变量与执行边界

### hypotheses

- H1：合成处理响应随时间增加；H2：T4 的 60 min 读数相对同组重复异常。

### variables

- 时间为 0/60 min
- 响应 response_mV
- 样本、批次与通道为定位维度

### controls

- C1/C2 为合成时间对照；T1-T3 为 T4 的同时间处理重复

### parameters

- 留一法中位数/MAD
- 最少基线 n=3
- 稳健 z 阈值 3.5
- 定量上限 100 mV

### resources

- measurements.csv
- device_log.json
- SYN-D01（合成设备标识）

### time_cost

- **analysis_minutes_estimate**：20
- **followup**："见 E_CHANNEL_SWAP；均为合成示例估计"

### risks

- 单次事件与异常共现不足以证明因果
- 留一法 n=3 的基线仍很小
- 通道交换可能改变其他条件

### confirmation_items

- **条目**：{"category": "safety", "note": "纯合成计算示例，无湿实验操作。", "status": "not_applicable"}
- **条目**：{"category": "ethics", "note": "不含人或动物数据。", "status": "not_applicable"}
- **条目**：{"category": "equipment", "note": "真实复测前须由设备负责人确认 SYN-D01 对应设备可用；此处设备亦为合成。", "status": "required"}
- **条目**：{"category": "expert", "note": "真实执行通道交换前须确认不会改变安全和测量条件。", "status": "required"}

## 不确定性

- 只有一个异常对象且没有独立复测；设备事件仅提供关联证据。
- 本例不估计真实实验效应或因果。
