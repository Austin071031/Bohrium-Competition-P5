# CHANGELOG

## v1.1.0-增益补齐

父版本 `v1.0.0-探针`（attempt 139550，已出分 56）。本版不据评语推导行为，只用父版本在固定案例类型上的可证伪失败：Wine 的整数编码 `class`（1/2/3）被当作数值测量、Concrete 的预测目标未被识别、组间比较缺正态性与多重比较校正、`result.json` 缺可机器核对的结构化结论。整份复制父版本到新目录后，新增 `scripts/statx.py` 并在 `run.py` 分析段接上四类增益：

1. **整数编码分组列识别**：`statx.integer_group_candidates` 把「连续小整数编码（0..k 或 1..k）或名称带 class/label/group/species 等提示」的数值列识别为分组因子，替代父版本只扫非数值列的选法。Wine 夹具上父版本 `group_field=null`、`group_comparison=[]`，本版 `group_field=class`、8 条组间比较。
2. **回归目标识别与回归分析**：`statx.regression_analysis` 在任务带预测信号时定位目标列（名称强信号 → task.md 点名 → 末列约定），对每个预测变量做简单线性回归（斜率/截距/标准误/R²/p/斜率 95% CI）并加一个 numpy 最小二乘多变量模型。Concrete 夹具上父版本无回归，本版 `y=strength_mpa`、8 条简单回归 + 多变量模型 R²=0.60。
3. **假设校验（正态性 + 多重比较）**：组间比较先行报 Shapiro-Wilk 正态性与 Levene 方差齐性，>2 组补两两 Welch t + Holm-Bonferroni 校正事后检验。父版本「normality was not tested」且无事后比较。
4. **结构化结论绑定效应量与区间**：`statx.build_conclusion` 产出 `result.json.conclusion`（verdict / primary_test / p_value / effect_size name-value-label / ci95 / practical_significance / caveats / needs_human_review）。父版本结论只散落在 `report.md` 自由文本里。

修掉三处实现缺陷：整数分组名提示里 `y` 作子串导致 `age_day` 被误判为分组（改为词元匹配 + 连续小整数码要求）；`y_col` 关键词里 `y`/`result` 太宽导致 `fly_ash` 被误判为目标（改为强信号词 + 末列约定）；`regression_analysis` 内循环把 `x=xs[p]` 后立刻 `x,yy=[],[]` 覆盖了原始引用导致全部回归返回零方差（改为 `raw_x`）。

## v1.0.0-探针

本题首个版本，父版本「无」。只做一件事：交出一份能跑通的骨架，让主产物尽早落盘，不加方向检查。五段管线（分类 → 有界机械修复 → 分析 → 交付核验 → 契约预填）一条命令串通，产出带全部 `output_contract` 字段与 `case_id` 的 `result.json`，以及清洗表、原始快照、规则与行数影响台账、统计、图形、报告、自检。详见该版本的 `README.md` 与 `SUBMISSION.md`。
