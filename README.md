# UtopiaLabTikZ · 高中实验仪器 TikZ 图库

在 LaTeX 题干、选项、答案或解析中绘制可编辑的仪器。图元有中文名称、读数参数和接线或连接锚点，可独立使用，也可作为题库的 Codex skill。先看[中文仪器图鉴与电表分度速查 PDF](examples/gallery.pdf)。

## 生物实验器材与细胞模型

物理参考图含螺旋测微器整机及读数窗、游标卡尺、毫米尺测木块和两种十进电阻箱。下载 [六页独立净图](examples/physics-reference-figures.pdf)、[一页物理图鉴](examples/physics-reference-plates.pdf) 或[多用电表整机净图](examples/multimeter-front.pdf)。化学参考图分洗气与冷凝、分离器皿、过滤与加热、气体装置四页。[化学器皿与装置图鉴](examples/chemistry-reference-plates.pdf)

[生物图鉴 PDF](examples/biology-atlas.pdf) 收录显微观察器材、细胞结构、有丝分裂和减数分裂各时期、配套实验装置。第 9–10 页是减数分裂八个时期，第 11 页是动物有丝分裂，第 12–16 页对应原题，第 16 页可放大核对人体细胞的五条引线。每个图元附调用名。[可编辑图鉴源码](examples/biology-atlas.tex)

按地区查卷可运行 `python tools/catalog.py --papers 西藏`。按题图检索可运行 `python tools/catalog.py --figures 密云 --json`，查看原卷页码或网页图、子图、裁框、着丝粒计数及标注位置。练习命题可用 `python tools/catalog.py --subject biology` 找到教学模型和参数。[分省真题与模拟卷](sources/biology-paper-selection.json) · [题图核对记录](sources/biology-figures.json)

```latex
\\begin{tikzpicture}
  \\pic[/utopia lab/plasmolysis=.65] (cell) {lab/plasmolysed-cell};
  \\draw (cell-wall) -- ++(.4,.35) node[right]{细胞壁};
\\end{tikzpicture}
```

## 输入读数，画一只表

在安装了 TikZ 的 TeX Live 或 MiKTeX 中，把本仓库的 tex 目录内容复制到当前文档旁边。也可以用 Python 安装到个人 TEXMF 或项目技能目录。PowerShell 下可执行

```powershell
python tools/install.py --texmf (kpsewhich -var-value=TEXMFHOME)
python tools/install.py --skill-dir .agents/skills
python tools/catalog.py 分液漏斗
python tools/catalog.py --meters --unit V --max 3
python tools/catalog.py --meters --unit mA --max 1 --divisions 50 --json
```

下面的两只电压表都有 3 V 量程，前者为 30 格，每格 0.1 V；后者为 100 格，每格 0.03 V。第二个表沿用 C65 器材规格，表壳为教学示意。以 XeLaTeX 编译。

```latex
\documentclass[tikz,border=3mm]{standalone}
\usepackage{utopialabtikz}
\begin{document}
\begin{tikzpicture}
  \UtopiaMeter{v-3-30}{exam}{1.8}
  \begin{scope}[xshift=3.5cm]
    \UtopiaMeter{c65-v-3-100}{bench}{1.8}
  \end{scope}
\end{tikzpicture}
\end{document}
```

量程预设也可以直接放在 pic 的参数中。多用表的 reading 取物理读数：下例的欧姆挡为 ×10，实际 200 Ω，对应表面标数 20。

```latex
\begin{tikzpicture}
  \pic[/utopia lab/preset=mm-ohm-x10,/utopia lab/reading=200] (m) {lab/multimeter};
\end{tikzpicture}
```

## 按题意组合化学装置

化学目录涵盖反应、夹持与加热、量取、称量、过滤、抽滤、分液、蒸馏、洗气、干燥、收集、电化学和清洗。每个器件提供连接锚点。可直接查看[化学仪器图鉴](examples/chem-equipment.pdf)、[十种操作装置](examples/chem-assemblies.pdf)与[完整装置代码](catalog/chem-assemblies.json)。配备名称和参考规格可在教育部发布的标准中核查。[普通高中化学教学装备配置标准](https://www.moe.gov.cn/srcsite/A06/s3732/202507/W020250701322477393561.pdf)

```sh
python tools/assemble.py --list
python tools/assemble.py --template simple-distillation --document -o distill.tex
python tools/assemble.py --spec examples/series-washing.json --document -o tubes.tex
```

自定义装置的 components 按放置顺序填写 name 和 instrument。同一个图元可重复放置。at 用厘米坐标；也可用 attach 把本器件的锚点对准已放置的器口。下面将漏斗斜口置于接收烧杯口的右下侧，相对位置会随接收器移动。

```json
{
  "components": [
    {
      "name": "receiver",
      "instrument": "beaker",
      "at": [
        0,
        0
      ],
      "options": {
        "level": 0.3
      }
    },
    {
      "name": "funnel",
      "instrument": "funnel",
      "attach": {
        "to": "receiver.mouth",
        "anchor": "tip",
        "offset": [
          0.55,
          -0.17
        ]
      }
    }
  ]
}
```

connections 用 from 和 to 指定两端，例如 first.outlet 和 second.inlet。kind 取 glass 或 hose；depart 与 arrive 是从各自管口向外的角度，flow 显示流向。工具用 XeLaTeX 实测每件仪器的锚点和包围框，在可用空间为两条管壁布线。给出 via 列表即可固定题中指定的路线，包括需要学生判断的错误接法。生成的 .tex 可以直接修改，导出后保留具名端点。[含障碍物的双洗气瓶示例](examples/series-washing.json)

## 选图

| 题图 | 可以控制的内容 |
| --- | --- |
| 电流表、电压表、检流计、微安表、毫安表、毫伏表 | 起止标值、格数、每格值、标数、指针方向；双量程及三量程表的有效量程、刻度排与接线柱 |
| 指针多用电表 | 直流或交流电流、电压、反向非均匀欧姆刻度、中值电阻、倍率、档位和表笔 |
| 力学测量与双缝干涉 | 刻度尺、游标卡尺、螺旋测微器及局部读数窗、秒表、干涉仪上的光源、狭缝、测量头或接收屏 |
| 化学器皿 | 烧杯、容量瓶与定容液面、分液漏斗与承接容器、滴定管、移液器皿、烧瓶、导管和洗气装置 |
| 生物及跨学科读图 | 光学显微镜、物镜、载玻片、计量和观察用容器 |

[图元及锚点](catalog/instruments.json) · [电表量程与分度](catalog/meter-scales.json) · [图鉴源文件](examples/gallery.tex)

每个电表档位均记录依据。原题数过的小格、厂商明确给出的总格数、有规格支持量程的示例分格、纯教学示例分别标注。对照指定试卷时，须核对原卷标数、格数、端子和指针读数。[表盘逐项证据](sources/meter-evidence.csv)

## 后台识别使用的仪器

三个题库分别在插件的 `manifest.json` 中指定 `ocr_subject`。运行 `python tools/sync_bank.py <题库项目目录>` 时，会按此字段生成该题库的 `assets/catalog/ocr.json`。图元、分度预设和组合装置都从同一版图库筛出。

识图录题、答案截图和 PDF 逐页识别都会向后台 CLI 说明如何查询本题库仪器。PDF 文字层可提前定位仪器；扫描图需要查图元时，后台带原图继续识别，提供对应参数、锚点和示例。普通题直接转录。[物理题库](https://github.com/YJW2000/UtopiaPhyCyclus) · [数学题库](https://github.com/YJW2000/UtopiaMath) · [化学题库](https://github.com/YJW2000/UtopiaChem)

## 题库内切换

在题库设置选择「自动」「原图」或「重绘图」。单题编辑器可对单幅图选「跟随项目」「原图」或「重绘图」，还可以调整图的分类。自动模式原位排可复刻线稿的 TikZ；实物图、无法可靠复刻的图及编译失败的候选使用原图。原始裁图随题保存在“相关图”，用于核对及手动切换。对照工具生成原图、重绘图与叠图，可标出读数、端子等关键局部。独立安装只含图库与技能，切换控件随题库应用提供。[题库项目](https://github.com/YJW2000/UtopiaPhyCyclus)

识图或 PDF 录题时，后台对标为模糊的照片或无法复刻的仪器裁图自动生成清晰化 PNG，随原始裁图保存。已有题目也可在编辑器切换「原图／清晰化预览」，并另存清晰化 PNG。独立使用时可运行以下命令。放大、亮度微调和受限锐化仅用于阅读，验收与计数仍回到原始裁图。[细胞图的分轮核对记录](sources/biology-clarity.json)

~~~sh
python tools/clarify_crop.py 原始裁图.png 阅读图.png --kind photo --scale 2
~~~

## 题源与逐图验收

题源覆盖 2017–2026 年大陆高中数理化生高考题和地区模拟题。选样列出试卷发布页、卷内位置、可用链接和文件摘要。目视确认的题图、OCR 名称命中、待筛图块及通过像素验收的图分别登记。地区按组织考试的市、区或县计算。[题源与口径](sources/README.md) · [已定位题图](sources/verified-figures.csv) · [精选模拟卷](sources/selected-mocks.csv)

只有同时通过原图前景和每个关键局部的颜色、边缘及语义复核，才记录为通过。颜色要求每通道误差不超过 8 的像素至少占 95%；关键轮廓允许偏移最多 1 像素。验收记录绑定原图与本次渲染的摘要。公开仓库保留有授权的完整对照和原题测量记录；当地参考库保存试卷与原始裁图。部分扫描题图仍未通过逐图验收，详情见[原题实测结果](benchmarks/field-reports.json)。

```sh
python -m pip install -r tools/requirements.txt
python catalog/check_meter_scales.py
python catalog/check_biology.py
python benchmarks/burette/evaluate.py
python tools/render_reference.py drawing.tex original.png rendered.png
python tools/compare.py original.png rendered.png review.json measurements
```

滴定管对照附有裁图、TikZ 源码、区域坐标、叠图与差分图；可用已安装的 Chromium 或 Chrome 重新生成原始 SVG 的参考栅格。[公有领域滴定管基准与署名](benchmarks/burette/SOURCE.md)

本版含 288 种图元，其中 70 项可用于物理、194 项可用于化学、83 项可用于生物、3 项可用于数学，跨学科器材共用同一图元。生物选卷含 38 套真题和 36 套模拟卷，两类分别覆盖大陆 31 个省级地区，共卷只计一次。33 条题图记录中，27 条对应可编辑的原题变体，6 条对应保留的显微照片。一条记录可含多个子图。图库另有 103 套电表量程与分度、12 种化学组合模板。分液漏斗可用 `/utopia lab/funnel shape` 在 `pear`、`conical`、`spherical` 三种外形间切换，液面、分层与活塞继续按同一组参数控制。103 套电表预设中，8 套在考试题图中逐格核对，4 套有厂家量程与格数依据，74 套有量程依据且分格为示例，17 套为教学变体。

本项目的原创代码和图元采用 [MIT 许可](LICENSE)。引用试卷及外部资料的权利归相应权利人。
