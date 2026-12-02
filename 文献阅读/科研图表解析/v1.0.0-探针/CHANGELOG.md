# v1.0.0-探针

- 新增能跑通的最小骨架：一条 `scripts/run.py` 读取 `/input/case.json` 与 `task.md`，盘点题目给出的 1 张原图片并解析全部原表，在 `/app/output/result.json` 预填 `case_id`、`output_contract` 字段、证据和运行状态。
- 未给像素的图注写入 `gaps`，不构造图像。结果不全时写 `status=partial`，并在 `limits` 说明缺少从像素标定坐标、曲线数字化和轴类型判断。不加曲线提取、光谱、统计图、显微或多子图方向检查。
- 夹具为自绘示例图 `figure1.png` 与原表 `table1.csv`（另有无像素的 Figure 2 图注），本地运行退出码 0，主文件 `result.json` 已落盘。
