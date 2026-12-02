# v1.0.0-探针

- 新增能跑通的最小骨架：一条 `scripts/run.py` 读取 `/input/case.json`（或 `input.json`）与 `task.md`，按是否提供旧表、来源材料和变更请求分类为核对、建表或维护，写出 `terms.json`、`pending.json`、`sources.json`、`evidence.json`、`changes.json`、`run-log.json`、`summary.md`，并在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、状态和不确定性。
- 只收录带原文短引文和具体位置的中英对应；有依据时合并重复词形；没有本地证据的条目进入待补证表；未取得全文只记录影响，不编造引文，也不为数量目标补造术语。结果不全时写 `status=partial`。不加方向检查。
- 夹具含 `case.json`、`task.md`、brief、来源卡，并另备核对与维护两份流程夹具。本地运行退出码 0，七个契约文件与 `result.json` 已落盘。
- 本题 API content 未给出 Harbor 挂载路径，公开案例包因无 Vouch 会话未能下载；路径按第五期开荒对写作题的约定。父版本：无。
