# literature-data-clean（探针骨架）

文献抽取记录的清洗与标准化最小骨架。评测环境安装路径为 `/skills/weekly-skill`。

## 一条运行命令

```bash
python3 /skills/weekly-skill/scripts/run.py
```

默认读取 `/input/case.json` 与 `/input` 下的抽取表，工作目录 `/app/work`，主产物写入 `/app/output/result.json`，并同时写出 `cleaned_table.csv`、`change_log.json`、`pending_review.json`。

## 能做什么

- 把已知同义字段名规到同一字段（R01），未映射字段单独列出。
- 对已知单位做换算并保留原值、公式与精度（R02）；未知单位不换算，进入待确认清单（R05）。
- 缺值保持空缺，不补造（R04）。
- 同一身份键下的重复抽取与数值冲突分别标记；不同来源或不同条件不合并（R06、R07）。
- 每条改动带规则编号和 `file:line` 证据。
- `result.json` 预填案例里的 `output_contract` 字段和 `case_id`；不能确定的写实测事实并标 draft。

## 不能做什么（本骨架的边界）

- 不做科学冲突裁决，字面换算不能替代它。
- 不把不同实验条件或不同来源错并成一条。
- 不提交预制答案，不把示例输出冒充正式案例结果。
- 未实现完整规则库增删界面或全量同义词系统；那些留给后续提分。

## 示例

`examples/` 中的输入与示意输出仅用于说明接口，不是正式测试案例。本地可用：

```bash
python3 scripts/run.py \
  --input <fixture>/input --work <fixture>/app/work --output <fixture>/app/output
```

依赖 Python 3.8+ 标准库，无需额外安装。
