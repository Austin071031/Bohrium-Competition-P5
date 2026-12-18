# SUBMISSION — curve-svg-render-contract v1.1.0（方向 B：渲染契约 + 审计）

## 好任务

从只剩 PNG/JPG 的科研图恢复“可计算的数据 + 可继续编辑的 SVG”是一个
双向问题：既要把像素读成数据，也要保证重绘出来的图不是一张截图，而是
文本可改、曲线/柱可改、颜色和图例与原文对应的矢量图。方向 B 把后者做成
**可检验的契约**：先生成 `render_contract.json` 说明画布、绘图区、轴、
刻度、系列、图例、边框、网格、标题和编辑性要求，再用一个独立的 SVG
解析审计器检查 E（可编辑性）/ S（风格对应）/ R（几何→数据往返）。
这能暴露“看起来画回来了但数据/文本对不上”的假成功。

## 好作品

- **一条命令**：`SKILL=/skills/weekly-skill; [ -d "$SKILL" ] || ...; python3 "$SKILL/digitize.py"`。
  无参数自动发现 `/input`、写 `/app/output`；同时保留固定三参数 CLI。
- **契约优先**：`case.json` 的 `case_id`/`output_contract` 优先；`result.json`
  每个契约字段都在**顶层**保留声明值（相对路径），嵌套 `output_contract`
  也保留；默认契约是 `data.csv` + `figure.svg`。
- **真实图测量**：黑/灰数据不再被当坐标轴（颜色 alpha + 白→色残差 +
  黑灰紧核心/边缘抑制）；图内 legend 用 swatch+文字证据识别（含单字母
  标签），按面积优先并拒绝无文字的数据碎片；开放边框、无 range、log y、
  frame-fraction y、内向/次刻度、宽 limits、隐藏边缘刻度、分组/对数/负
  基线竖棒、JPG、marker、虚线均支持。
- **独立审计**：`scripts/svg_audit.py` 只读 SVG、CSV 和契约，不读提取
  掩膜。检查无 `<image>`/base64/foreignObject、真实 `<text>`、每个 series
  的矢量对象、刻度值/标签、轴名、legend、颜色、边框、网格、标题；并把
  SVG 几何反算回数据单位与 `data.csv` 逐点比较。`audit.json` 给出
  per-series n_svg/n_csv/nrmse/max_abs/pass 和 verdict。
- **状态诚实**：只有测量 status 为 success 且 audit verdict 为 pass 才
  报 success；否则降为 partial，并把 audit issues 写入 uncertainty。
- **独立文件**：B 的技能树与 A 方向零共享文件（独立模块名、独立
  `digitize.py`/`recover.py`、独立契约/审计模块），不是 A 的打包副本。
- **可复现**：内置 Pillow 合成示例与 `scripts/audit_selftest.py`；不需要
  matplotlib/pandas/scipy，不需要网络。

## 好效果（本地合成证据，不是官方隐藏题分数）

### 22 个真实风格 Matplotlib 合成回归

- **22 / 22 数据与 SVG 检查通过**；最坏 series NRMSE = **0.00559**
  （0.56% 轴跨度）。
- **22 / 22 audit verdict = pass**，**0 个 audit issue**；所有
  `roundtrip.pass = true`。
- **最坏 roundtrip nrmse = 5.84e-6**（bars_grouped）；各 series 的
  `n_svg == n_csv`，`max_abs` 约 1e-5 以内。
- 覆盖：linear/log/fraction、legend inside/outside/lower-left/single/four、
  black/gray/color names、open axes、no range、inward ticks、wide limits、
  grouped/black/log/negative bars、markers+dashed、JPG、meta pixel anchors、
  labels-only ticks、case.json contract、no contract。

### 7 个 Pillow 合成示例自检

`scripts/audit_selftest.py` 生成 linear+legend、log、fraction+open、bars、
gray/black、JPG、case.json contract 七个示例，跑真实 CLI，并检查：

- 数据/契约/SVG 检查，加上 `render_contract.json` 存在、case_id、tick
  数；`audit.json` 存在、verdict pass、editability、roundtrip；
- **163 / 163 检查通过**；
- 最坏 series NRMSE = **0.0114**（gray_black 的 gray；约 1.14%）。

### 与 A 方向的关系

A 的交付重点是“数据计量恢复”；B 在同样稳健的测量基础上额外交付
**显式渲染契约 + 独立 E/S/R 审计**，并用审计结果决定最终 status。
两者独立打包、零共享文件，都针对 v1.0.0 的真实图失败根因做了修复
（轴掩膜吞黑线、legend swatch 被当数据、开放边框失败、契约只写嵌套、
case_id 错误、首条命令占位符不可执行、打包带 results/logs/占位
src/reproduce.py 等）。

## 范围与诚实边界

- 不做 OCR：轴名、刻度标签、legend 名来自 meta；没有 meta 文本就不能
  凭空造出正确标签。
- 图例/标注遮挡住的原始数据不可见；线跟踪按插值桥接，并在 uncertainty
  说明。不是对遮挡区真值的声称。
- 不支持 3D、极坐标、多 y 轴、横向棒、堆叠面积图；装饰线若与 series
  同色，可能被当数据，覆盖率/状态会标记弱结果。
- roundtrip 证明的是 CSV 与 SVG 经契约互相一致；它不是“测量值等于未知
  原图真值”的证明。后者由覆盖率与本地合成 truth 测试单独检查。
- 以上都是本地合成证据；不声称已进入榜单前三，也不把本地测试当官方
  隐藏题分数。

## 复现

```bash
python3 "$SKILL/scripts/audit_selftest.py"
```

示例由 `scripts/make_fixtures.py` 在运行时生成，技能包不携带 PNG/JPG。
