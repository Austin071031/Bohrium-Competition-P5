# Iris 显式协议执行

仅在 `case.json`/`task.md` 明确要求新的 5 个划分、2 个估计器 Iris 分类实验时使用。执行器把任务给定的协议转写为 JSON，不自动选择数据版本、划分、模型、超参数或指标。

## 输入合同

配置必须包含：

- `protocol`: 固定为 `five_split_two_estimator_accuracy_v1`。
- `data_path`: 相对 `/input` 的数据文件；不得使用 `..` 或绝对路径逃逸。
- `id_column`: 可选的原始样本 ID 列；缺省时以排除表头后的物理数据行号作为 ID。
- `feature_columns`、`target_column`: 按任务原义填写，不增删特征。
- `estimators`: 恰好两项，每项含唯一 `name`、完整 `class` 和显式 `params` 对象。类必须实现 `fit(X, y)` 和 `predict(X)`。不得用库默认划分或未核对的默认参数替代任务协议。
- `splits`: 恰好五项，每项含唯一 `split`、任务给定的 `seed`、非空 `train_ids` 和 `test_ids`。同一数组不得重复，训练与测试不得相交，所有 ID 必须存在于原数据。
- `pair`: `left` 和 `right` 必须是两个估计器名称，差值方向固定为 left−right。

当前执行器只实现准确率：逐测试样本比较预测与真实标签，`accuracy=n_correct/n_test`。任务要求其他指标时，不得改用准确率冒充；需另写并验证相应计算。

## 执行

```bash
python /skills/weekly-skill/scripts/iris_protocol.py run \
  --input /input --config /app/work/iris_protocol.json --work /app/work
```

输出：

- `iris_predictions.csv`：逐 split、estimator、样本的预测、真实标签和正确标记；
- `iris_scores.csv`：10 个 split×estimator 组合的 `n_test`、`n_correct`、accuracy；
- `iris_analysis_fragment.json`：10 个派生观察、覆盖对账、5 个同划分配对及可投影趋势；
- `iris_run_manifest.json`：配置/数据/预测/分数 SHA-256 和实际运行计数；
- fragment 的 `protocol_runs`：当前配置、manifest、预测和分数路径，以及 10 个组合/5 个配对的机器核对要求。

把 fragment 中五类内容合并进主 `analysis.json` 的 `observations`、`coverage`、`paired_checks`、`protocol_runs` 和 `deliverable.trends`：按 ID 追加并检查冲突，不得覆盖已有记录。审计器要求恰好 10 个唯一 split×estimator 观察和 5 个唯一同划分配对，不能只靠 coverage 自报数量。每个分数用 `work_csv_cell` 绑定原始数据路径、实际生成的 scores CSV 行与 accuracy 单元格；审计器核对值及配对元数据。

执行器失败时保留错误和未解决项，按 partial 路径继续，不猜参数、不换模型。含随机性的估计器必须按题面在 params 中显式固定相应随机状态。`verify` 会核对当前配置/数据/manifest/产物哈希，并在独立工作目录重新执行协议、比较 predictions 和 scores；修改当前配置、索引或估计器后，旧的 complete 结果不能继续通过复验。

## 本地验证

`python3 scripts/iris_protocol_selftest.py` 使用临时手写分类器，非 Iris 正式答案。测试覆盖 10 个分数和 5 个差值的独立手算核对、篡改分数、重复测试 ID、训练/测试重叠、追加合并、遗漏组合/配对、当前配置篡改、协议独立重跑及结果保留。真实任务仍需使用题面指定的数据与估计器库；本测试不证明任何正式案例得分。
