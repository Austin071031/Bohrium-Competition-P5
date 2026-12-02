# 科研图表解析（v1.0.0-探针）

这是第五期「文献阅读 / 科研图表解析」（`challenge-f35e4ca5`）的开荒探针骨架，不加方向检查。

## 做什么

一条命令读取 `/input/case.json` 与材料，盘点题目要求的那 1 张原图片，解析全部原表，把带 `case_id` 和 `output_contract` 字段的 `result.json` 写到 `/app/output`。未给像素的图注写入 `gaps`，不构造图像。曲线数字化、坐标轴类型判断不在本骨架范围内；结果记为诚实的 `partial`。

## 怎么跑

```bash
python3 /skills/weekly-skill/scripts/run.py \
  --case /input/case.json \
  --input-root /input \
  --work /app/work \
  --output /app/output/result.json
```

技能安装根目录是 `SKILL.md` 所在目录，评测时通常为 `/skills/weekly-skill`。

## 示例夹具（仅示例，不是正式案例）

夹具含一张自绘折线图 `figure1.png`、一张原表 `table1.csv`，以及只给图注、不给像素的 Figure 2。运行后应得到退出码 0，并写出含 `figure`、`tables`、`gaps` 的 `result.json`。

## 限制

- 不把缺像素的图补造出来。
- 不从像素里标定数据坐标，也不把不确定的轴类型写成事实。
- 不提交预制正式答案。不领取 GitHub 公开链接附加分。
