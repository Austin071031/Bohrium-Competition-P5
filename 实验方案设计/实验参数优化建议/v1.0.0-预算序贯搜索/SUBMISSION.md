# challenge-ec02b694：预算约束下的多响应序贯实验搜索

## 好任务

真实实验优化不是只给一个“看起来最好”的参数点：历史响应可能互相冲突，已测点不应无意重复，下一轮还受成本、机时、批量和轮次上限约束。本作品解决的是**下游预算化多响应序贯实验设计与停止控制**：把有限参数域、实测历史、响应测量口径和预算转成可复算的下一批建议，并明确何时停止。

它明确不做候选方案可行性审查、版本修复或 schema 迁移；也不把启发式探索距离称为置信区间，不宣称模型收敛。材料缺失、可读但无法判断的输入、运行失败分别记录为 `missing_material`、`cannot_judge`、`execution_failure`。

## 好作品

提交根目录即独立 Skill，仅使用 Python 3 标准库，无随机数、外部依赖、二进制或符号链接。入口支持 `prepare`、`run`、`finalize`，显式提供 `--input`、`--work`、`--output`、`--search-plan`，平台默认路径分别为 `/input`、`/app/work`、`/app/output`、`/app/work/search_plan.json`。

关键流程：

1. 读取实际 `case.json` 和 `task.md`，记录 SHA-256，先写诚实 partial 结果。
2. 校验有限数值/枚举域、笛卡尔积硬上限、历史点域内性、响应值与单位、测量定义、非负成本、归一化方向和证据 JSON Pointer/行锚点。
3. 默认排除已评价设置，只有显式 `replication_requested: true` 才允许重复。
4. 用公开的确定性反距离加权插值（IDW，幂次 2）预测各响应，以归一化最近距离作探索项，以单次成本占总预算比例作成本惩罚。
5. 按 `预测效用 + 探索权重×最近距离 - 成本权重×成本比例` 排序，再用已声明的多样性惩罚贪心选择严格负担得起的批次。
6. 根据候选耗尽、预算不足、最大轮次、低 acquisition 和实测目标效用判断停止；停止时 `next_batch` 为空，但验证完整时仍可 `complete`。
7. 分离历史实测与候选预测，保留上一轮记录和本轮完整评分/选择轨迹。原 `output_contract` 字段名和形状通过 `contract_fields` 回退解析及 `contract_results` 保留，同时保留 `case_id/status/sources/uncertainty/change_records/synthetic`。

交付输出为 `result.json`、`next_batch.json`、`candidate_scores.csv`、`search_trace.json`、`optimization_report.md`、`validation.json`、`run_manifest.json`。方案内容包含响应测量定义、对照、资源、假设、风险/异常和专家确认项。

本地合成例可从作品根目录复跑：

```bash
WORK="$(mktemp -d)"
OUT="$(mktemp -d)"
python3 -B scripts/sequential_search.py run \
  --input examples/synthetic/input \
  --work "$WORK" \
  --output "$OUT" \
  --search-plan examples/synthetic/input/search_plan.json
```

示例全部为虚构涂层干燥数据，不是正式案例、隐藏答案、真实供应商报价或安全批准。

## 好效果

以下仅为**实际本地运行结果**，不声称平台成绩、基础 Agent 对比增益或正式案例表现：

- 合成例端到端退出码为 0，`validation.valid=true`。2 个有限数值参数产生 12 个组合；3 个已测设置被排除，9 个剩余候选全部评分。
- 实际选中 `(temperature_c=70, airflow_m_s=1.0)`，预测效用 `0.638724637681`、acquisition `0.651008908929`；第二点在多样性调整后选中 `(temperature_c=40, airflow_m_s=1.5)`，预测效用 `0.588418604651`、基础 acquisition `0.64312928277`、多样性调整后 `0.622186224274`。
- 两点合计成本 20、时间 60 min；加入已消耗的成本 30、时间 90 min 后恰好达到总上限 50、150 min，未超预算。两点均为预测，未冒充实测。
- 相同输入在两个 disposable 临时目录独立运行，七个输出文件逐字节一致。
- 负例 1 将历史温度改为域外 45 degC：退出码 2，`status=cannot_judge`，错误 `observation_out_of_domain`，partial `result.json` 与 manifest 保留。
- 负例 2 将归一化区间反转为 `[10,0]`：退出码 2，错误 `invalid_normalization`，partial 结果保留。
- 停止测试把 `max_rounds` 设为已运行轮数：退出码 0，`status=complete`，`next_batch=[]`，停止原因为 `max_rounds`，证明无可执行下一批不等于验证失败。

局限：IDW 对稀疏、噪声大或强非线性历史可能不可靠；距离不是统计不确定度；贪心批次不保证组合全局最优；当前预算模型对每个新运行采用统一成本/分钟数；安全、伦理、设备校准和真实资源可用性仍须专家确认。未运行组织方固定案例，未进行平台提交，也未虚构任何评分。
