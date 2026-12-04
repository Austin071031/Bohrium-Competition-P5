# Task (EXAMPLE fixture — illustrative only, not an official case)

用 `materials/reservoir_monthly.csv` 制作一张可投稿的 2024 年叶绿素 a (chlorophyll_a) 月度趋势图：

1. 先读 `materials/dictionary.json` 的字段语义、单位与缺失哨兵，按其口径处理缺失、重复与非法值；不得插补。
2. 选择合适图型并说明理由与被排除的图型（例如为什么不用饼图或并列柱）。
3. 三条站位曲线要能在灰度打印和色觉障碍条件下区分；误差含义、样本量、单位必须在图注里写清。
4. 导出 PNG（≥300 dpi）与矢量格式，图注可脱离正文独立读懂。
5. 输出 `result.json`，预填 case.json 中 `output_contract` 的全部字段，缺失的写 null 并注明原因。
