# v1.0.0-导出规格账本｜提交说明

## 好任务

**适用对象与场景**：已有 matplotlib 作图脚本、只差“按规范把图导出并证明导对了”的科研图稿。输入是平台提供的技术要求 JSON 和带 `make_figure()` 的脚本；产出是指定 `file_name` 的 TIFF/PDF/EPS、逐项 `preflight.json` 和符合平台约定的 `result.json`。

**典型输入**：`file_name`、格式、物理尺寸、DPI、颜色模式、压缩方式、字体/嵌入、透明度、线宽下限、文件大小限制，以及可选的 `output_contract`。字段名/嵌套/单位会随案例变化，本方向把它当作唯一契约：每个归一化值都带 JSON pointer 和明文假设。

**明确不处理**：不选科学内容、不造数据、不重画图、不决定结论；上游数据或文案本身有误，应先在别的方向修。也不把“改 DPI 标签”“插值放大”当作恢复原生细节。

**为什么值得做**：导出事故往往不是图画错，而是“预览正常、文件交付不合格”——尺寸/分辨率/色彩/压缩/压缩字的细节、字体没嵌、矢量被栅格化、边缘被裁、报告与文件对不上。把这些做成确定性的“要求→计划→导出→实测→报告”账本，能让每次交付可复算、可核对，并把做不到的事如实标出来。

## 好作品

**入口与分工**：
- `SKILL.md`：运行契约（/input、/app/work、/app/output；固定三参数 CLI；result 含 case_id 与全部 output_contract 字段；诚实 partial）和流程。
- `export_artwork.py` + `scripts/pipeline.py`：一条命令的组合与异常降级。
- `scripts/spec.py`：容错读要求（别名、嵌套、单位、列表），保留 pointer/假设/未知键。
- `scripts/plan.py`：物理尺寸/像素网格/页面点数的派生；TIFF 用取整后的像素尺寸反推 figsize。
- `scripts/render.py`：载入 `make_figure()`；字体回退与字形覆盖；可见线宽/标记边下限；排版修复；TIFF/Pdf/Eps 导出；颜色/压缩/透明处理；EPS 原 Prolog 包装适配。
- `scripts/inspect_artifact.py`：对完成文件实测（TIFF tags；PDF 页框/字体/图像 ppi/颜色/透明/带 CTM 的线宽；EPS DSC/字体资源/颜色/图像/线宽）；可选真实渲染。
- `scripts/preflight.py`、`scripts/result.py`：每项 required/measured/pass、all_pass、方法/证据、限制，以及契约结果。
- `references/`：要求字段、导出规则、preflight 字段；`examples/minimal/`：合成示例；`scripts/selftest.py`：本地自检。

**关键判断规则**：
1. 只有全部 gating 检查通过、图存在、契约字段都可落地，`status` 才是 success；否则 partial 并写原因。
2. 格式不能承载的属性（TIFF 的字体对象、EPS 的对象级 alpha）标 `applicable:false` 或 limitation，不伪装成实测通过。
3. 不满足的要求不静默改语义：指定压缩不可用、CMYK PDF 没有 Ghostscript、透明+CMYK TIFF 冲突等都会在检查里失败。
4. 排版溢出先尝试约束布局、换行、有界缩小、移入画布；仍溢出才把 tight bbox 缩入目标页面，并记录方法。EPS 该适配用 PostScript 包装，保持矢量与嵌入字体，不栅格化。
5. 报告中的数值来自完成文件；可选渲染不可用时不声称外部软件已验证。

**复用方式**：新案例只需把要求 JSON 和作图脚本放在一起，按固定命令执行；输入目录/输出目录也可作为兜底。先看 `preflight.json.failed_checks`、`uncertainty`、`limitations`，再看 `result.json.output_contract`。

## 好效果

**本地实跑（全部是自建合成样例，不是官方隐藏案例）**：

| 验证 | 输入 | 实测结果 |
| --- | --- | --- |
| 合成示例三格式 | `examples/minimal`（TIFF 120×90mm/300dpi/RGB/LZW；PDF 透明背景/嵌入字体/矢量；EPS 嵌入 Type 3/矢量） | 三例均 exit 0、`all_pass=true`、`status=success`；检查数 TIFF 17/17，PDF/EPS 各 19/19；TIFF 实测 119.97×90.00mm/300dpi，PDF/EPS 实测 120×90mm；PDF/EPS 有真实 Ghostscript 渲染记录 |
| 颜色与嵌入 | CMYK 与灰度 TIFF；CMYK 与灰度 PDF（Ghostscript 转换）；CMYK/灰度 EPS（PostScript 颜色算子替换） | 均得到对应颜色模式；PDF/EPS 仍嵌入字体且保留矢量；检查通过 |
| 透明度 | 透明 TIFF（RGBA）、透明 PDF、透明 EPS（仅背景） | 对应 alpha 实测为透明；EPS 的半透明图元被扁平化并在 limitations 中写明 |
| 图像分辨率诚实性 | `imshow` 合成图，要求 600dpi | 实测嵌入图像有效 ppi=600；源栅格原生 ppi 较低，已写入 limitation，未声称恢复原生细节 |
| 特殊字形 | 含中文、希腊字母、Å、µ 的合成图 | 缺字自动回退到已安装字体（本机 Arial Unicode MS），检查通过并在 limitations 记录回退字体 |
| 容错要求 | 别名/嵌套（`requirements`、`size`、`resolution`、`colour_space`、`fonts` 对象等）；无单位英寸尺寸；输出契约改文件名/带 result 字段/未知字段 | 别名/嵌套解析通过；无单位英寸按图尺寸重解释并记假设；契约改名的副本可生成；未知字段为 null 且 result 为 partial |
| 排版压力 | 超长标题、画布外 figure 文本、溢出图例/刻度 | 触发 constrained layout/换行/缩小/移入/最终 tight 适配；内容完整；PDF 有效线宽按页面变换测量通过 |
| 诚实失败 | 180×120mm/600dpi/LZW TIFF 限 100KB | `max_file_size_kb` 失败，`status=partial`，保留实测字节数，不谎报通过 |
| 失败路径 | 坏 JSON、脚本无 `make_figure` | 仍写出 preflight/result（若可构造），exit 1，错误写入 uncertainty；无图时不声称成功 |

**预览与目检说明**：`outputs/final/` 的三格式预览都由真实成品经 Pillow/Ghostscript 渲染；本次用 OCR、文本抽取、ASCII 缩略图和像素/墨迹边界复核，未发现空白、缺标题或主要标签缺失。本次会话的模型没有图像输入能力，未进行人眼查看；上述结论来自程序化读取和渲染核验，不冒充人工目检，也不把这些合成结果说成官方评分。

**仍会失败/有限制的写法**：
- 官方隐藏案例不可得（公开数据集只含 manifest），以上都是合成夹具；不声称任何平台分数。
- PDF 的 CMYK/灰度转换与页面适配依赖 Ghostscript；没有该外部工具时会在检查里失败并保持 RGB 页面，不会伪装完成。
- EPS 无对象级 alpha，半透明图元只能扁平化并披露；EPS 的位图颜色转换目前只替换矢量颜色算子，3 分量 `colorimage` 若存在会如实报告混合结果。
- TIFF 线宽只能从生成该栅格的渲染上下文测量，无法从像素中独立读回矢量线宽；报告已注明方法与限制。
- 要求字体未安装时会做已披露的替代并使字体检查失败；紧适配会整体缩放内容并记录；不承诺任何具体平台分数或排名。
