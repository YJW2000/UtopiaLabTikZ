# 题源与仪器定位

本目录索引 2017–2026 年中国大陆高中数学、物理、化学、生物高考试题与区域模拟考试。可按器材名称、试卷、PDF 页和题号查找原图。索引同时保留学校与考试机构发布的材料、出版社选编及题库转载；发布平台可从各卷的 `host` 与 `page_url` 查明。

本次索引有 714 项，成功打开 692 份文件，全文检查覆盖 7,179 页。其余 22 项在题源目录中保留访问状态。主索引逐图核对了 35 组器材，另有两组在整页扫描中单独定位的生物学器材。2,005 个嵌入位图候选和 2,269 组文字命中可用于继续筛查。模拟卷选样包含 109 个不同文件的 119 个年科记录，覆盖 40 个年份与学科组合，每个组合有两个或三个地区。按年科记录计，北京各区占 111 个，地级市组织的统测占 7 个，按学校所在地列入的校内诊断占 1 个。

## 找图

| 想查的内容 | 打开的文件 |
| --- | --- |
| 已经目视确认的仪器 | [逐图位置](verified-figures.csv)。给出题干或选项、卷内题号、图名、PDF 页、矩形及原始尺寸；PDF 矢量裁片另列内部路径数。 |
| 扫描件中的生物仪器 | [补充逐图位置](supplementary-locators.csv)。含温州选考适应性测试比色杯、四川校内高一开学考试物镜和载玻片。温州卷同时收录在主索引；四川校内开学考试列作补充。 |
| 表盘量程、总格数和分度 | [量程依据](meter-evidence.csv)。区分真实试题、厂商规格和配置标准，每格数值与该行单位配套。 |
| 每学科每年选了哪些模拟卷 | [模拟卷选样](selected-mocks.csv)。按年份和学科保留两个至三个不同地区，列出正文中命中的本学科词和可复核页。 |
| 同一卷有无原 PDF 或分张扫描 | [题源目录](papers.csv) 与 [逐页原图链接](source-page-images.csv)。文件摘要、题源网页、下载地址、合集中成员名都可用作复查依据。 |
| 年度与地区覆盖 | [覆盖统计](coverage.csv)。按已打开文件计数，同一理综卷可服务于多个学科；出版社节选、附答案版和页面合成版均保留材料性质。 |
| 更多候选仪器 | [原文及 OCR 命中](instrument-mentions.csv)、[原生位图位置候选](figure-candidate-locations.csv)、[器材与图库对照](instrument-coverage.csv)。题号字段标有 `guess` 的来自相邻文字推断。 |
| 怎样重新截取原始图形 | [已选位图](verified-selections.csv)、[已选 PDF 矢量图](verified-vector-selections.csv) 是提取命令的输入。 |

模拟卷选样以区级一模、二模、统测和诊断为主。“地区”按实际组织考试的市、区或县计算，北京市各区占多数。2017 年已纳入广州市毕业班综合测试数学、佛山市教学质量检测理综；2018 年数学包含广州市综合测试，2021 年生物包含温州市选考适应性测试。济南样本来自山东省实验中学校内诊断，单列学校所在地。湛江调研数学卷只确认毕业届别，保留链接并排除在年度统计之外。筛选要求能打开来源、有至少六张 PDF 页、卷首有考试正文标志、正文内命中该学科至少三个不同关键词。选样列同时给出卷首是否能识别地区。试题及答案所在的前后页可共同入选；转排版或答案单行标注仍需要查看原页。模拟材料存在多个版本，每种来源记录不等同于新的考试场次。

## 坐标和证据

PDF 页从 1 计，矩形以页面左上角为原点，单位为 PDF 点（1/72 英寸）。嵌入位图按原始像素提取，保留软遮罩。矢量图的预览以 300 dpi 渲染，同时可以从本地档案打开含原始绘制指令的 PDF 裁片。试管夹、玻璃棒、支架、液面以及操作不当的题图均可通过图号回查。对读数图，以源图可见标注和题干规定的挡位为准。

一条词命中只说明该页出现器材名称。OCR 对单位、数字和学科术语可能误识别。候选矩形可能对应徽标、分子结构、数据图、其他题目或同一图内的多个器皿；整页扫描没有可拆的 PDF 图块。文字中未出现名称的器材及整页扫描内的局部图形有漏检可能。查原图时可以看 [逐图位置](verified-figures.csv) 里的目视确认记录，也可以直接打开整页核查。原图定位与 TikZ 像素比对分别验收；候选行及目视定位本身均不代表已重绘或通过像素比对。

## 本地复核

依赖 Python、PyMuPDF、Pillow、requests 和 beautifulsoup4。Windows 全页 OCR 另需 `winsdk` 与可用的中文简体 OCR 语言包。以下命令在仓库根目录运行，`../UtopiaLabTikZ-references` 指向仓库之外的本地题源目录。

```powershell
python tools/corpus_replay.py ../UtopiaLabTikZ-references exam-2026-b343bcbdf4b8 exam-2022-c7865bb3b21a
python tools/corpus_index.py ../UtopiaLabTikZ-references
python tools/corpus_ocr.py ../UtopiaLabTikZ-references --all-pages
python tools/corpus_index.py ../UtopiaLabTikZ-references --publish-only
python tools/corpus_sample.py ../UtopiaLabTikZ-references
python tools/corpus_candidates.py ../UtopiaLabTikZ-references
python tools/corpus_vector_search.py ../UtopiaLabTikZ-references --topic meter
python tools/corpus_crop.py ../UtopiaLabTikZ-references sources/verified-selections.csv
python tools/corpus_vector_crop.py ../UtopiaLabTikZ-references sources/verified-vector-selections.csv
python tools/corpus_index.py ../UtopiaLabTikZ-references --publish-only
python tools/corpus_coverage.py ../UtopiaLabTikZ-references
```

第一行可按需指定一个或多个卷 ID。后续索引与生成统计的命令会根据本地已有题源重新生成 CSV；应在拥有相应题源的副本中运行。两个裁图命令接收任意同表头的选择文件，可选自己已下载的卷。重取原 PDF 和 ZIP 成员时校验原文档 SHA-256。按网页逐张发布的试卷逐张校验原图摘要，重新合成 PDF 时文件标识符可能变化，页面顺序与源图摘要可用于复核。

公开目录提供来源、元数据和图形定位；本地题源目录保存原卷、原分辨率裁图、矢量原裁片、OCR 行与人工抽查记录。每个来源的使用条件应按其发布页核查。

## 生物真题、模拟卷和逐图核对

分省选卷表含 38 套真题和 36 套模拟卷，均可按省级地区检索。记录写明可打开的版本、完整 PDF 或公开卷页图、图像摘要和已核对的题图。陕晋宁青等共卷只登记一次。西藏拉萨二联采用公开的生物分科重排题页，青海西宁复习检测采用公开的卷首图。[分省选卷](biology-paper-selection.json)

题图记录分别登记图中可见条数、给定核型、逐极或逐核计数、黑白形态、字母及引线落点。两像素容差的覆盖分数只适用于记录中的裁框、分辨率及配准方式。显微照片保存原图，局部模式图以题中画出的范围为准。[题图证据与教学模型](biology-figures.json)

细胞线稿的逐轮记录给出原图摘要、取样范围、允许的轮廓偏差和最终结果。对比前后数值时须采用同一图的配准和分辨率。显微照片另存阅读副本，低对比度区域里的重叠结构仍按原片判读。[细胞清晰度与配准记录](biology-clarity.json)

## 代表性入口

- 中国科学技术大学出版社的图书配套材料提供分卷物理试题节选，表盘可按原试题号定位。[出版社资源页](https://press.ustc.edu.cn/2024/0927/c29310a655240/page.htm)
- 北京区级质量检测可从年度专题追到原卷和参考答案。[2022 年各区高三一模](https://www.gaokzx.com/c/202202/58924.html)
- 全国各地卷的公开汇集可按发布者提供的 SHA-256 与实际下载文件逐一比对。[题源汇集项目](https://github.com/qingshuo/China-Gaokao-Papers-Collection)
- 教育行业标准可核对高中所配电表量程、多用电表及电路实验装备。[福州市教育局刊载的教育行业标准](https://jyj.fuzhou.gov.cn/zfxxgkzl/gkml/gzdt/202507/P020250721636776433218.pdf#page=119)

## 物理和化学原卷与复习图样

13 幅物理原题图与 7 幅化学原题图均记录原卷、题号、裁框、局部核对和缩印情况。逐图检索可用 `python tools/catalog.py --subject physics --figures` 或 `--subject chemistry --figures`。从试卷印图提取的轮廓分数与严格验收结果分别记录。本轮通过严格验收的是北京东城 2022 年一模第 8 题 A、B 两图。[物理原卷记录](physics-instrument-review.json) · [化学原卷记录](chemistry-instrument-review.json)

用户提供的两页物理复习材料、单独的多用电表图片及五张化学复习资料按上传图的散列和像素坐标定位。这些资料里的仪器名称可与原卷同名，器口、液面、刻度和端子仍须按所录题图逐项核对。化学选型亦可参照青岛高中化学考前资料第 1–3 页中的仪器和装置分类。[物理图样记录](physics-reference-profiles.json) · [化学图样记录](chemistry-reference-profiles.json) · [青岛高中化学考前阅读材料](https://whty-msmx-public-source-1256736654-cdn.huijiaoyun.com/421126/uploads/studio/ue/2024/06/04/665f1afa13391/1717508858_0787_88828.pdf#page=1)

358 幅物理和化学图按 300 和 150 dpi 渲染。记录列出紧凑排版和放大复查的印宽、小字字号与细线保留率；描边字须对照渲染件目检。[逐幅缩印结果](instrument-print-review.json)
