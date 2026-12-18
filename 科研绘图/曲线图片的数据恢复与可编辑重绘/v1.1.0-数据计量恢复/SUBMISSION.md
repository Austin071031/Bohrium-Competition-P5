# SUBMISSION — curve-data-metrology v1.1.0（方向 A：数据计量恢复）

## 好任务

科研图常常只剩下 PNG/JPG，原始数据表和图源文件都丢失了。只把图“画回来”
不够：用户需要的是**可计算的数据**（data.csv）和**可继续编辑的矢量图**
（figure.svg），而且结果必须能在下一次运行中复现。这个任务把“读图”拆成
可检验的计量问题：坐标框/刻度 → 轴范围 → 系列颜色与类型 → 图例/网格 →
曲线中心线或竖棒顶端 → 数据单位 → 可编辑 SVG，并接受 `case.json` 的
`output_contract` 与 `case_id`。它对应的正是科研复现、图表再利用和
无障碍重绘中的真实痛点。

## 好作品

本版本是一个**可独立运行、零占位符**的技能包：

- **入口**：`SKILL.md` 第一条命令直接可跑；`digitize.py` 无参数时自动发现
  `/input`、写 `/app/output`，同时保留固定三参数 CLI。
- **输入契约**：优先读 `case.json` 的 `case_id`/`output_contract`，其次
  `meta.json`/`task.md`；`result.json` 的**每个契约字段都放在顶层**并保留
  声明的相对路径值，同时保留嵌套 `output_contract`。不再只写嵌套对象或
  绝对路径。
- **真实图的难点**：黑/灰数据不再被当作坐标轴；图内图例（包括单字母标签）
  用“短横/矩形色块 + 文字证据”识别并移除；无上/右边框、meta 无 range、
  log y、frame-fraction y、内向刻度、次刻度、宽轴范围、边缘刻度隐藏、
  分组竖棒、负基线、JPG、marker、虚线都能处理。
- **数据与编辑性分开验证**：`data.csv` 是独立的数据表；`figure.svg` 只有
  真正的 `<text>` 与 `<polyline>`/`<rect>`，按 `data-series` 分组，没有
  `<image>`、base64 或 foreignObject。
- **诚实状态**：只有两轴校准达到 high/medium 且各系列覆盖/点数达标才报
  `success`；否则 `partial` 并在 `uncertainty` 写明具体原因。
- **可复现自检**：内置 Pillow 合成示例与 `scripts/selftest.py`，无需网络、
  matplotlib、pandas 或 scipy。
- **打包卫生**：技能包文本-only，无二进制图片、无 `results/`、无 `logs/`、
  无占位 `src/reproduce.py`，native trace 只保留一份。

## 好效果（本地证据，不是官方隐藏题分数）

### 1) 22 个真实风格合成回归（开发期用 Matplotlib 生成，非官方题）

覆盖：linear/log/fraction、legend inside/outside/lower-left/single/four-series、
black/gray/color names、open axes、no range、inward ticks、wide limits、
bars（grouped/black/log/negative）、markers+dashed、JPG、meta pixel anchors、
labels-only ticks、case.json contract、no contract。

- **22 / 22 通过**（脚本逐例检查 case_id、顶层契约、series 完整性、数据
  NRMSE、SVG 文本/颜色/系列组/无位图）。
- **最坏 series NRMSE = 0.00559**（相对轴跨度，约 0.56%）；多数案例在
  0.2% 左右。
- **SVG 审计 22 / 22 通过**：每个案例的 tick 文本数、轴名、legend 名、
  series 颜色与矢量对象都与 meta 对齐，无 `<image>`/base64。

| 案例组 | 覆盖点 | 结果 |
| --- | --- | --- |
| linear_legend / linear_legend_outside / legend_lower_left / single_legend / four_series | 图内/图外/左下/单系列/四系列图例 | PASS |
| log_y / log_labels / fraction_open / wide_limits | 对数、分数轴、开放边框、无 range、宽 limits | PASS |
| gray_black / color_names / markers_dashed / jpg_case | 黑灰分离、颜色名、marker/虚线、JPG | PASS |
| bars_black / bars_grouped / bars_log / bars_negative | 竖棒、分组、对数轴、负基线 | PASS |
| ticks_inward / meta_pixels / labels_only | 内向刻度、meta 像素锚点、字符串/标签刻度 | PASS |
| contract_case / no_contract | case.json 顶层契约与默认契约 | PASS |

### 2) 技能包内 7 个 Pillow 合成示例自检

`scripts/selftest.py` 生成 linear+legend、log、fraction+open、bars、gray/black、
JPG、case.json contract 七个示例并跑真实 CLI：

- **114 / 114 检查通过**（exit、status、case_id、契约、series、逐系列
  NRMSE、SVG 无位图/文本/轴名/legend/颜色/矢量组、无参数入口）。
- 最坏 series NRMSE = **0.0114**（约 1.14%）；全部 < 3% 自检阈值。

### 3) v1.0.0 零分根因的针对性修复

| v1.0.0 问题 | v1.1.0 修复 |
| --- | --- |
| 轴掩膜把黑色/灰色数据线当坐标轴，黑线只剩极少数点 | 中性深色 ink 只用于框/刻度；数据用颜色 alpha+残差，黑/灰用紧核心与深色边缘抑制 |
| 图内 legend swatch 被当数据，误差最大 0.19 | 小横条/矩形+文字证据识别 legend，按 swatch 面积优先，移除后再跟踪 |
| 开放边框图报 `plot box not detected` | 从长游程/计数+完整范围找底/左边框，允许曲线穿过边框，无上/右边框也可用 |
| `result.json` 只写嵌套 output_contract、值为绝对路径、case_id 不对 | case.json 优先；顶层逐字段写声明值；嵌套与顶层都保留 |
| SKILL.md 首条命令有占位符不可执行 | `SKILL=/skills/weekly-skill; [ -d ... ] || ...; python3 "$SKILL/digitize.py"` 一条可跑 |
| 打包带 results/logs/占位 src/reproduce.py 等 | 技能树文本-only；提交包清理这些目录；native_trace 恰好一份 |

## 范围与诚实边界

- 不做 OCR：轴名、刻度标签、legend 名来自 meta；没有 meta 文本就不能凭空
  造出正确标签。
- 图例/标注遮挡住的原始数据不可见；线跟踪按插值桥接，并在 uncertainty
  说明。不是对遮挡区真值的声称。
- 不支持 3D、极坐标、多 y 轴、横向棒、堆叠面积图。装饰线若与 series
  同色，可能被当数据；覆盖率/状态会标记弱结果。
- 以上全部是**本地合成证据**；未把本地测试当作官方隐藏题分数，也不声称
  已经进入榜单前三。

## 复现

```bash
python3 "$SKILL/scripts/selftest.py"
```

输入示例由 `scripts/make_examples.py` 运行时生成，不随包携带 PNG/JPG。
