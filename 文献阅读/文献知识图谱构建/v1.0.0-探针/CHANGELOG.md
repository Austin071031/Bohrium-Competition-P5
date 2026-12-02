# v1.0.0-探针

- 新增能跑通的最小骨架：一条 `scripts/run.py` 读取 `/input/case.json` 与 `task.md`，载入两篇独立论文材料，在同一张图谱里保留两篇节点与来源，在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、证据和运行状态，并导出可读的 `graph.json`。
- 每个实质节点和边使用该篇 `source_id`、JATS `paragraph_id` 与原文短引；跨篇相同表面形式记为不得合并，不把第一篇元数据套到第二篇，也不合并跨篇数值结果。结果不全时写 `status=partial`，并在 `limits` 说明未做完整实体类型和深层关系抽取。不加方向检查。
- 夹具为两篇自拟短文加 `corpus-manifest.json`、`material.json` 和仅供核对的 `secondary-publisher.xml`，本地运行退出码 0，主文件 `result.json` 已落盘。
