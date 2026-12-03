# CHANGELOG

## v1.0.0-初版

- 新建立题：统计分析与结果解读（科研数据分析赛道）。
- 交付 `SKILL.md`（英文，frontmatter name/description）+ 一条运行命令
  `scripts/reproduce.py` + `scripts/stat_engine.py`。
- 管线五段职责：分类（按 task.md 关键词与数据结构判定两样本/多样本/配对/
  相关/回归/描述）、有界机械修复（缺失报告、精确重复去重、1.5×IQR 异常值
  标记保留、类型转换、零方差识别，全部留痕）、分析（正态性/方差齐性先行，
  按规则选择检验，效应量与 95% 置信区间，Holm 多重比较校正）、交付核验
  （契约字段齐全性检查）、契约预填（可确定字段填实测值，无产物填 null+原因，
  无 FILL 占位）。
- 支持三种数据来源：case.json 内嵌数据、CSV/JSON 文件、SQLite 数据库。
- 本地夹具（两组比较，含缺失值/异常值/重复记录/字符串类型）跑通，退出码 0，
  `result.json` 带 `output_contract` 字段与 `case_id`。
