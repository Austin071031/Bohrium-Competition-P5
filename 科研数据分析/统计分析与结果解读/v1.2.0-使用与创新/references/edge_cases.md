# 边界情况与失败模式

技能对以下情况**显式识别并处置**，不静默修改、不掩盖：

| 情形 | 处置 |
| --- | --- |
| 无任何可加载数据 | `status=partial`，`status_reason` 写明，`result.json` 仍落盘 |
| 缺失值 | 按列计数报告；分析用 pairwise-complete；不零填充、不静默删行 |
| 异常值 | 1.5×IQR 规则标记并保留；解读注明参数估计对异常值敏感 |
| 重复记录 | 精确重复行删除（保留首现），计数与索引报告，样本量修正后再统计 |
| 样本量不足（n<3 或 <2） | 正态性/方差齐性/效应量返回 `null` + 原因，不硬算 |
| 组内方差为零 | 识别并排除出需要方差的检验，报告，不伪造 |
| 假设不成立（非正态 / 方差不齐） | 自动改用非参数或 Welch 检验并说明理由 |
| 多重比较 | 事后两两 Holm 校正（报原始与校正值）；≥2 测量列再跨列家族 Holm，不靠换方法凑显著 |
| 单位不明（无列级证据） | `unit=null`、`unit_stated=false`，写入 `conclusion.needs_human_review` 与 `uncertainty`（`unit_unbound`），不把别的列单位抄过来、不换算 |
| 多预测变量设计矩阵奇异 / `lstsq` 失败 | 记 `note`，多重回归不作为主检验，退回简单回归，不抛未捕获异常 |
| 数据库多表 | 按行数最多的非 `sqlite_%` 表选表（行数相同按表名升序），选中表写入 `data_provenance`、其余写入 `sqlite_tables_skipped` |
| 数据库连接失败 / 表为空 | 捕获异常，写入 `change_records` 与 `status_reason`，走 partial 路径 |
| 契约字段无对应产物 | 该字段置 `null`，`uncertainty` 写明原因 |

原则：**能算就算，算不了就诚实说缺什么**。任何写入 `result.json` 的数字都
来自实测数据或脚本计算，绝不补造缺失的软件状态或科研数据。

## 复现条件

- 随机性：仅 n>5000 时的正态性检验使用 `numpy.random.default_rng(0)` 固定种子
  子采样；其余计算无随机性。
- 依赖：numpy、scipy、pandas、matplotlib（题面 `scientific-python` 预装工具）。
- 版本记录：`result.json.sources` 与 `run.log` 记录产物清单与执行状态；
  依赖版本由平台运行时记录，脚本不伪造版本号。
