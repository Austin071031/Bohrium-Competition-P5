# v1.0.0-探针

- 新增能跑通的最小骨架：一条 `scripts/run.py` 读取 `/input/case.json`（或 `input.json`）与 `task.md`，按提纲声明的来源状态分类后写出可编辑的 `discussion.md`，在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、状态和不确定性。
- 研究事实、设计边界和阴性结果直接写入正文；待核实问题保持未核实，不写成已经存在的缺陷；不添加材料外的含糊设防；正文不另附来源表或自评表。结果不全时写 `status=partial`。不加设防语表等方向检查。
- 夹具含 `case.json`、`task.md`、研究记录和带来源状态的提纲，本地运行退出码 0，主文件 `result.json` 与 `discussion.md` 已落盘。
- 本题 API content 未给出 Harbor 挂载路径，公开案例包因无 Vouch 会话未能下载；路径按第五期开荒对写作题的约定。父版本：无。
