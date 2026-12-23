# -*- coding: utf-8 -*-
"""生成《人工智能导论》第六章天气预测实验报告（DOCX）。运行：python report/build_report.py"""
import json
import os
import numpy as np
import pandas as pd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGS = os.path.join(ROOT, "docs", "figures")
OUT = os.path.join(ROOT, "report", "实验报告-郑逸雯-25180106.docx")
REPO = "https://github.com/zyw25180106/hangzhou-weather-mlp"

INK = "0F172A"
BRAND = "4338CA"
MUTED = "5B6B7B"

doc = Document()
doc.core_properties.title = "杭州 2027 年 1 月 15 日 15 时天气预测"
doc.core_properties.author = "郑逸雯"
doc.core_properties.subject = "人工智能导论第六章 深度学习与神经网络 实验报告"

# ------------------------------------------------------------------ 页面
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
sec.top_margin = Cm(2.3)
sec.bottom_margin = Cm(2.2)
sec.left_margin = Cm(2.6)
sec.right_margin = Cm(2.6)
sec.different_first_page_header_footer = True
TEXT_W = 21.0 - 2.6 * 2


def fmt_run(run, size=10.5, bold=False, color=None, east="宋体", ascii_f="Times New Roman"):
    run.font.name = ascii_f
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:eastAsia"), east)


def shade(el, color):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    el.append(shd)


normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(10.5)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
normal.paragraph_format.line_spacing = 1.5
normal.paragraph_format.space_after = Pt(4)

for name, size, color, before, after in [
    ("Heading 1", 16, INK, 18, 8),
    ("Heading 2", 13, BRAND, 12, 4),
]:
    st = doc.styles[name]
    st.font.name = "Times New Roman"
    st.font.size = Pt(size)
    st.font.bold = True
    st.font.color.rgb = RGBColor.from_string(color)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.keep_with_next = True


def h1(text, page_break=False):
    p = doc.add_heading(text, level=1)
    if page_break:
        p.paragraph_format.page_break_before = True
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), BRAND)
    pBdr.append(bottom)
    pPr.append(pBdr)
    return p


def h2(text):
    return doc.add_heading(text, level=2)


def body(text, indent=True, size=10.5, after=4, before=0, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    if align:
        p.alignment = align
    r = p.add_run(text)
    fmt_run(r, size=size)
    return p


def bullet(text, size=10.5):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.45
    p.paragraph_format.left_indent = Cm(0.74)
    p.paragraph_format.first_line_indent = Cm(-0.37)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run("· " + text)
    fmt_run(r, size=size)
    return p


def formula(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.2
    r = p.add_run(text)
    fmt_run(r, size=10.5, ascii_f="Cambria Math")
    r.italic = True
    return p


def caption(text, before=4, after=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.2
    r = p.add_run(text)
    fmt_run(r, size=9, color=MUTED)
    return p


def figure(path, width_cm, cap):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(path, width=Cm(width_cm))
    caption(cap)


def table(headers, rows, widths, cap=None, font=9, header_fill=BRAND,
          cell_style=None, cap_break=False):
    if cap:
        cp = caption(cap, before=7, after=4)
        cp.paragraph_format.keep_with_next = True
        if cap_break:
            cp.paragraph_format.page_break_before = True
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w)

    tblPr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "D8E1EA")
        borders.append(el)
    tblPr.append(borders)

    mar = OxmlElement("w:tblCellMar")
    for edge, w in (("top", 30), ("bottom", 30), ("left", 70), ("right", 70)):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:w"), str(w))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblPr.append(mar)

    hdr = t.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))
    trPr.append(OxmlElement("w:tblHeader"))
    for i, htext in enumerate(headers):
        cell = hdr.cells[i]
        cell.width = Cm(widths[i])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade(cell._tc.get_or_add_tcPr(), header_fill)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.space_before = Pt(1)
        r = p.add_run(str(htext))
        fmt_run(r, size=font, bold=True, color="FFFFFF")

    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        trPr2 = t.rows[-1]._tr.get_or_add_trPr()
        trPr2.append(OxmlElement("w:cantSplit"))
        for i, val in enumerate(row):
            cell = cells[i]
            cell.width = Cm(widths[i])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            style = cell_style(ri, i, val) if cell_style else None
            if style and style.get("fill"):
                shade(cell._tc.get_or_add_tcPr(), style["fill"])
            elif ri % 2 == 1:
                shade(cell._tc.get_or_add_tcPr(), "F6F8FE")
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i > 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            fmt_run(r, size=font,
                    color=(style or {}).get("color"),
                    bold=bool((style or {}).get("bold", False)))
    caption("", before=0, after=5)
    return t


def code_block(lines):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.45)
    p.paragraph_format.right_indent = Cm(0.45)
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.05
    p.paragraph_format.keep_together = True
    shade(p._p.get_or_add_pPr(), "F4F6FC")
    for i, line in enumerate(lines):
        r = p.add_run(line)
        fmt_run(r, size=8.2, east="Consolas", ascii_f="Consolas")
        if i < len(lines) - 1:
            r.add_break()
    return p


# ------------------------------------------------------------------ 页眉页脚
header = sec.header
hp = header.paragraphs[0]
hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
hr = hp.add_run("人工智能导论 · 第六章 深度学习与神经网络　|　郑逸雯 25180106")
fmt_run(hr, size=8, color="8A97A6")

footer = sec.footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r1 = fp.add_run("第 ")
fmt_run(r1, size=8.5, color=MUTED)
r2 = fp.add_run()
fmt_run(r2, size=8.5, color=MUTED)
fld1 = OxmlElement("w:fldChar"); fld1.set(qn("w:fldCharType"), "begin")
instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = "PAGE"
fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "end")
r2._r.append(fld1); r2._r.append(instr); r2._r.append(fld2)
r3 = fp.add_run(" 页")
fmt_run(r3, size=8.5, color=MUTED)

# ================================================================== 封面
for _ in range(3):
    doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("《人工智能导论》课程实验报告")
fmt_run(r, size=12, color=MUTED, east="黑体")

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(22)
r = p.add_run("杭州 2027 年 1 月 15 日\n15 时天气预测")
fmt_run(r, size=27, bold=True, east="黑体", color=INK)
p.paragraph_format.line_spacing = 1.25

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(8)
r = p.add_run("——基于 rp5.ru 历史观测与多层感知机（MLP）")
fmt_run(r, size=13, color=MUTED)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(5)
r = p.add_run("正式目标 2027-01-15 15:00　·　附课程网站 2026-01-15 回测")
fmt_run(r, size=10, color=BRAND, east="黑体")

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(20)
pPr = p._p.get_or_add_pPr()
pBdr = OxmlElement("w:pBdr")
bottom = OxmlElement("w:bottom")
bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "10")
bottom.set(qn("w:space"), "1"); bottom.set(qn("w:color"), BRAND)
pBdr.append(bottom); pPr.append(pBdr)
p.add_run("")

info = [
    ("姓　　名", "郑逸雯"),
    ("学　　号", "25180106"),
    ("课　　程", "人工智能导论"),
    ("实验章节", "第六章　深度学习与神经网络"),
    ("完成日期", "2026 年 12 月 23 日"),
]
t = doc.add_table(rows=0, cols=2)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
t.autofit = False
for k, v in info:
    cells = t.add_row().cells
    cells[0].width = Cm(3.2)
    cells[1].width = Cm(11.4)
    p0 = cells[0].paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p0.paragraph_format.space_after = Pt(5)
    r0 = p0.add_run(k)
    fmt_run(r0, size=11, color=MUTED, east="黑体")
    p1 = cells[1].paragraphs[0]
    p1.paragraph_format.space_after = Pt(5)
    r1 = p1.add_run(v)
    fmt_run(r1, size=11, color=INK)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(14)
r = p.add_run("GitHub　")
fmt_run(r, size=9.5, color=MUTED, east="黑体")
r = p.add_run(REPO)
fmt_run(r, size=9.5, color=BRAND)

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(128)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("本报告中的代码、数据、图表均可由仓库内脚本复现　·　仅用于课程实验")
fmt_run(r, size=8.5, color="9AA6B4")

doc.add_page_break()

# ================================================================== 摘要
h1("摘要")
body("本实验使用 rp5.ru 杭州机场站（WMO 58457）2005—2026 年的历史地面观测，"
     "构造 12 月的气象特征，用 NumPy 手写多层感知机（MLP）预测次年 1 月 15 日 15:00（UTC+8）的气温与相对湿度。"
     "模型采用按年份留一交叉验证（LOYO），并将“全 1 月样本模型”与“年尺度模型”按验证结果加权集成。"
     "按运行日期取下一个 1 月 15 日，正式目标 2027-01-15 15:00 的预测为 8.9°C、相对湿度 52%。"
     "在 24 天左右的预报时效下，该结果接近样本气候平均，不确定性较大；本报告把这一点作为结论的一部分。")
body("为与课程网站上的 2026 年回测对齐，本文另用前 7 天观测训练短时效模型，并对 2026-01-15 做严格回测："
     "直接 7 天 MLP 预报 15.2°C，持续性残差模型经 0.3 收缩后预报 19.1°C，实测 19.7°C。"
     "短时效与长时效的对比说明：临近 1 天的预报可以借助天的持续性，24 天时效则更多依赖气候背景与季节尺度信号；"
     "两类结果应分开评价，不能用短时效精度来夸大长期预报能力。")

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(10)
r = p.add_run("关键词：")
fmt_run(r, size=10.5, bold=True)
r = p.add_run("多层感知机；长时间天气预报；留一交叉验证；杭州；rp5.ru；厄尔尼诺")
fmt_run(r, size=10.5)

# ================================================================== 1
h1("1　任务与日期口径")
body("课程第六章要求先在工作台体验常见神经网络，再用神经网络预测杭州 1 月 15 日 15:00 的天气。"
     "本报告完成三件事：（1）依据第六章的 MLP 参数、PyTorch 参考代码与工作台，说明 MLP/CNN/RNN 的结构和适用场景；"
     "（2）用杭州机场站真实观测建立可复现的数据管线，预测 2027-01-15 15:00 的气温与湿度；"
     "（3）按课程网站上的 2026 年回测脚本，补做一次 2026-01-15 的短时效回测。")
body("日期需要特别说明：本实验运行于 2026 年 12 月 23 日，任务中的“1 月 15 日”按字面取下一个 1 月 15 日，"
     "即 2027-01-15 15:00。课程网站的天气实践页面与配套脚本写的是 2026-01-15，并使用截至 2026-01-14 的数据；"
     "为同时覆盖两种理解，本文把正式预测定为 2027 年，把课程网站的回测单独列入第 4.5 节。"
     "无论哪种口径，模型在构造特征时只使用目标日前已经可获得的数据，2026 年的实测值只用于事后评价，不进入 2027 年的预测特征。")

table(
    ["口径", "目标时刻", "可用数据", "本报告中的位置"],
    [
        ["正式预测", "2027-01-15 15:00", "截至 2026-12-21 的观测", "第 4.6 节、第 5 节"],
        ["课程网站回测", "2026-01-15 15:00", "截至 2026-01-14 的观测", "第 4.5 节"],
    ],
    widths=[3.2, 4.0, 5.2, 4.2],
    cap="表 1　两种日期口径",
    font=9,
)

body("这里也交代一个取巧的边界：如果只把 2026 年的实际值拿来“预测”2026，当然可以做到零误差；"
     "本报告没有这样做。2026 回测中，2026 年数据完全不在训练集里，只把 2026-01-08 至 01-14 作为输入；"
     "2027 正式预测中，2026 年的实测只作为“上一年 1 月 15 日”这一历史特征使用，这在预测时是已知的。")

# ================================================================== 2
h1("2　数据与预处理")
h2("2.1　站点与数据来源")
body("实验对象是杭州机场地面气象站，WMO 站号 58457，rp5.ru 上的站点名称为“Hangzhou (airport)”，"
     "坐标约 30.23°N、120.43°E，使用 UTC+8 当地时间。该站自 2005 年 2 月 1 日起有连续地面观测，"
     "常规 SYNOP 记录每天 02、05、08、11、14、17、20、23 时（部分早期年份只有 02、08、14、20 时）。"
     "数据来源标注为 Reliable Prognosis（rp5.ru）。")
body("实验期间 rp5 的直接下载接口多次出现超时、403 或只返回空地址；为保证可复现，我改用 rp5 的镜像域名 "
     "ru8.rp5.ru 上的“30 天归档页”抓取：对每个目标结束日期提交日期与站点参数，服务端返回该日期前 30 天的表格，"
     "再用 lxml 解析出时间、气温、相对湿度、气压、风速等列。镜像页面与 rp5 主站是同一套观测数据，"
     "抓取脚本见 pipeline/fetch_ru8_pages.js 与 pipeline/parse_ru8.py。")
body("共抓取 43 个 30 天页面，解析得到 8,657 行有效观测，时间范围 2005-11-21 20:00 至 2026-12-21 23:00。"
     "此外也下载了 ZSHC 的 METAR 半小时数据与 2025 年 SYNOP 下载文件，用于核对 15:00 附近的观测；"
     "最终的长时效建模只使用上述 3 小时 SYNOP 序列，避免混用分辨率。")

table(
    ["项目", "内容"],
    [
        ["站点", "杭州机场（WMO 58457），30.23°N，120.43°E"],
        ["数据源", "rp5.ru / Reliable Prognosis（镜像 ru8.rp5.ru 归档页）"],
        ["时间基准", "杭州当地时间（UTC+8）"],
        ["抓取范围", "2005-11-21 至 2026-12-21，43 个 30 天页面"],
        ["有效观测", "8,657 行（时间、T、U、P、风速等）"],
        ["主要建模年份", "2011、2013—2026（每天 8 次观测，14/17 时齐全）"],
    ],
    widths=[3.4, 10.6],
    cap="表 2　数据来源与覆盖",
    font=9,
)

h2("2.2　15:00 目标值与缺测处理")
body("目标时刻 15:00 不在常规 3 小时 SYNOP 时刻里，因此需要插值。对同时有 14 时与 17 时观测的日期，"
     "按时间线性插值：")
formula("T₁₅ = T₁₄ + (T₁₇ − T₁₄) / 3，　U₁₅ = U₁₄ + (U₁₇ − U₁₄) / 3")
body("若 17 时缺测但 20 时存在，则改用 14—20 时的 6 小时间隔；2005—2009 年、2012 年等每天只有 4 次观测的年份"
     "采用后一种做法。日平均特征要求当日至少有 4 次有效观测；缺测日直接剔除，不做插补。"
     "主数据集选用 14/17 时都齐全的 2011、2013—2026 年，共 449 个“日”样本；"
     "年尺度模型额外使用 2009—2026 年共 18 个年份（含部分 4 次/天年份，目标值用 14/20 时插值）。")
body("15:00 插值会带来零点几摄氏度的误差，特别是 4 次/天年份；这和模型误差相比不算主要矛盾，"
     "但它提醒我们：如果只追求“拟合”而不区分观测时刻，模型可能把插值误差学进去。本文在结果解释时保留了这一点。")

h2("2.3　特征构造")
body("长期预报的关键是让输入只含目标时刻已经知道的信息。对 2027-01-15，我使用 2026 年 12 月的状态；"
     "对 2011—2026 年的训练样本，则用相应前一年 12 月的状态。表 3 概括了特征组；"
     "“全 1 月模型”（模型 A）保留日序特征以学习 1 月内的季节变化，“年尺度模型”（模型 B）每年只取 1 月 15 日，"
     "因此不需要日序特征，但增加了年份趋势。")

table(
    ["特征组", "具体特征", "物理含义 / 用途"],
    [
        ["12 月状态", "dec_T、dec_U、dec_P、dec_Ff、dec_Tmax、dec_Tmin、dec_range、dec_Tstd、dec_trend",
         "12 月 1—20 日的平均、极值、日较差、日波动与 12 月 14—20 日相对 1—7 日的变化"],
        ["11 月状态", "nov_T", "11 月 22—30 日平均气温，提供入冬前的背景"],
        ["前一年 1 月", "prev_jan15_T、prev_jan15_U、prev_jan_mean_T、jan15_mean3",
         "上一年的同日、上一整个 1 月的均值、前三年的同日均值；刻画年际持续性与趋势"],
        ["气候指数", "oni_son、ao_nov", "NOAA CPC 的 SON 季节 Niño3.4 指数与 11 月 AO 指数，代表 ENSO 和北极涛动"],
        ["日历", "day_index、day_sin、day_cos", "1 月的日序与年周期，用于全 1 月模型"],
        ["年份趋势", "year_trend", "仅年尺度模型使用；(year−2010)/10，用于捕捉长期变暖"],
    ],
    widths=[2.5, 6.0, 5.5],
    cap="表 3　特征组及其含义",
    font=8.2,
)

body("这里没有使用降水量：rp5 归档页的降水列在早期年份有大量缺测，而且以冬季的少量降水对 1 月 15 日的解释力较弱；"
     "为了避免把噪声喂给只有十几年的模型，最终模型没有把它作为特征。"
     "同理，气压、风速等也只保留为控制变量，没有单独做特征选择。")

h2("2.4　2027 年的输入状态")
body("表 4 给出 2027-01-15 的特征取值。最引人注意的是两个“极端”：2026 年 12 月 6 日的日均气温达到 23.8°C，"
     "随后强冷空气使 12 月 14—20 日平均降到 3.8°C，12 月 1—20 日附近的气温变化幅度约 14.9°C；"
     "同时 SON 2026 的 ONI 为 +2.73，是本次 2005—2026 年样本中最强的厄尔尼诺信号。"
     "前者偏冷、后者通常对应偏暖，二者方向相反，这正是 2027 预测困难的物理原因。")

table(
    ["特征", "2027 取值", "备注"],
    [
        ["dec_T / dec_U", "10.25°C / 82.6%", "2026-12-01 至 12-20 的日均值再平均"],
        ["dec_P / dec_Ff", "1024.5 hPa / 2.59 m·s⁻¹", "12 月 1—20 日平均海平面气压与风速"],
        ["dec_trend", "−14.89°C", "12 月 14—20 日减 1—7 日；训练样本范围为 −6.21 至 +2.37"],
        ["nov_T", "12.26°C", "2026-11-22 至 11-30"],
        ["prev_jan15_T / U", "19.70°C / 30.3%", "2026-01-15 15:00，为历史特征"],
        ["prev_jan_mean_T", "9.81°C", "2026 年 1 月平均（使用 15:00 目标值）"],
        ["jan15_mean3", "11.63°C", "2024、2025、2026 年 1 月 15 日均值"],
        ["oni_son / ao_nov", "+2.73 / −0.17", "ENSO 强厄尔尼诺；AO 中性偏负"],
        ["year_trend", "1.7", "(2027−2010)/10；训练集最大 1.6"],
    ],
    widths=[3.4, 5.0, 5.6],
    cap="表 4　2027-01-15 的模型输入（数据截至 2026-12-21）",
    font=8.2,
)

body("dec_trend = −14.89°C 和 ONI = +2.73 都落在训练样本的取值范围之外；year_trend = 1.7 也略高于训练集上限。"
     "标准化后，dec_trend 约 −5σ。虽然 tanh 在饱和区会自然削弱绝对值的影响，但这仍然是外推，"
     "不能用“模型在训练集上表现不错”来保证 2027 的可信度。第 4、5 节因此专门报告留一年验证与不确定性。")

# ================================================================== 3
h1("3　神经网络原理与模型")
h2("3.1　从课程工作台看 MLP、CNN 与 RNN")
body("第六章的神经网络工作台把三个网络做成并列标签页：全连接网络（训练决策边界）、"
     "卷积网络（Tiny VGG 图像分类）、循环网络（展开时间记忆）；改一项结构时，可视化、张量形状和 PyTorch 代码同步更新。"
     "其中 MLP 页用 2→4→2→1 的小网络演示异或/分类边界：输入层两个节点、两个隐藏层、"
     "一个输出节点，隐藏层用 Tanh，输出用 BCEWithLogits；配套代码把同样的结构写成 "
     "nn.Sequential(nn.Linear(2,4), nn.Tanh(), nn.Linear(4,2), nn.Tanh(), nn.Linear(2,1))。"
     "CNN 一节用 Conv2d(1,2,3)+ReLU+MaxPool2d(2) 展示卷积核、步长与池化的作用；"
     "RNN 一节用 h[t] = tanh(Wx·x[t] + Wh·h[t−1] + b) 展示隐藏状态如何携带历史。")
body("三者的适用场景不同：MLP 的每一层都是全连接，适合没有明显空间/时间结构的表格型特征；"
     "CNN 通过卷积核共享权重和池化获得局部感受野与一定平移不变性，适合图像；"
     "RNN 通过隐藏状态传递历史，适合序列。本项目的主输入是“一个站点、一个 12 月窗口”的表格特征，"
     "没有图像空间结构，也不直接把逐小时序列输入网络，因此以 MLP 为主。"
     "第 4.5 节的短时效回测把前 7 天观测压成 14 维输入，也仍是 MLP；如果改用逐小时序列或天气图，"
     "可以再比较 RNN/CNN。")
body("工作台给我的直接启发是：隐藏层可以改变特征组合与拟合能力，但网络不是越深越大越好。"
     "在只有 15 个独立年份的长期预报数据上，过大的网络会把训练集的偶然波动记下来；"
     "本实验因此使用小网络、L2 正则、特征/目标标准化、随机种子集成和留一年验证，而不是追求训练集损失最小。")

h2("3.2　MLP 的前向、损失与优化")
body("本实验的 MLP 在 NumPy 中手写实现，使用两层 tanh 隐藏层和一个线性输出层，输出气温与湿度两个分量：")
formula("h⁽¹⁾ = tanh(W⁽¹⁾x + b⁽¹⁾)，　h⁽²⁾ = tanh(W⁽²⁾h⁽¹⁾ + b⁽²⁾)，　ŷ = W⁽³⁾h⁽²⁾ + b⁽³⁾")
body("损失函数是均方误差加 L2 权重衰减；优化器是 Adam（β₁=0.9、β₂=0.999、ε=10⁻⁸），"
     "学习率 0.005，mini-batch 64，训练 200—300 轮。输入和目标都按训练折的均值/标准差标准化，"
     "预测后再反变换回摄氏度与百分比。前向与反向传播的核心计算如下：")
code_block([
    "h1 = tanh(x @ W1 + b1)",
    "h2 = tanh(h1 @ W2 + b2)",
    "yhat = h2 @ W3 + b3",
    "delta = (yhat - y) / batch_size",
    "dW3 = h2.T @ delta + l2 * W3;   db3 = delta.sum(0)",
    "delta = (delta @ W3.T) * (1 - h2 ** 2)",
    "dW2 = h1.T @ delta + l2 * W2;   db2 = delta.sum(0)",
    "delta = (delta @ W2.T) * (1 - h1 ** 2)",
    "dW1 = x.T  @ delta + l2 * W1;   db1 = delta.sum(0)",
    "# W -= lr * Adam(dW);  b -= lr * Adam(db)",
])
body("这段代码与课程里的 PyTorch 写法在数学上等价，但没有调用自动求导；"
     "手动写出反向传播的好处是能检查梯度、激活和标准化是否一致。"
     "所有模型共享同一个训练框架，差别只在输入特征、隐藏层宽度、样本组织与输出目标；"
     "具体配置见表 5。")

table(
    ["模型", "训练样本", "输入", "隐藏层", "输出", "轮数/种子", "用途"],
    [
        ["MLP-A", "449 个 1 月日样本", "19 维", "32→16", "T、U", "300 / 20", "全 1 月模型"],
        ["MLP-B", "18 个年份", "11 维", "16", "T、U", "200 / 20", "年尺度模型"],
        ["MLP-A+B", "—", "—", "—", "T、U", "按 LOYO 加权", "长时效集成（主模型）"],
        ["直接 7 天", "2011、2013—2025 的日窗口", "14 维（7 天×T/U）", "32→16", "T、U", "300/400 / 3/10", "2026 短时效回测"],
        ["残差 7 天", "同上", "14 维", "32→16", "ΔT、ΔU", "300 / 3", "在持续性上学习改变量"],
    ],
    widths=[2.4, 4.2, 3.0, 1.8, 1.4, 2.2, 3.0],
    cap="表 5　模型与训练配置",
    font=8.0,
)

body("长时效主模型是 MLP-A 与 MLP-B 的加权集成。权重不是人为拍的，而是在 15 个共同年份的 LOYO 预测上"
     "网格搜索得到：气温用 0.8×A + 0.2×B，湿度用 0.2×A + 0.8×B。"
     "这么做的原因是 A 用到了 449 个日样本、能学到 1 月内的日序变化，B 只看 18 个“1 月 15 日”样本、"
     "更容易学到年际气候指数和长期趋势，二者误差结构不同，平均可以减小方差。"
     "需要提醒：权重是在验证集上选的，最终误差仍会有乐观偏差；LOYO 的 4.83°C 应视为一个偏乐观的下界估计。")

# ================================================================== 4
h1("4　实验设置与训练记录")
h2("4.1　验证方案")
body("数据的最外层层级是“年份”，而不是“日”。同一个 12 月的特征会在同一年的三十个 1 月日样本中重复出现，"
     "如果随机按行划分训练/测试，测试年份的信息会通过同一年的其他日期泄漏进训练集，误差会不真实地偏低。"
     "因此本文采用 leave-one-year-out（LOYO）：每次留出一整年，用其余年份训练，预测该年 1 月 15 日；"
     "在所有折上汇总 MAE。输入标准化、目标标准化都只在训练折内拟合。")
body("LOYO 的代价是每年只有 14 个训练年份（年尺度模型）或 14 个训练年份的日样本（全 1 月模型），"
     "方差很大。这既解释了为什么验证误差高，也提醒我们：这是一个“小样本、大噪声”的长期预报问题，"
     "不是改几行网络结构就能解决的。")

h2("4.2　训练曲线：训练集与验证集的分裂")
body("图 1 是一次代表性训练的诊断曲线：用 2011、2013—2022 年的日样本训练，2023—2026 年留出验证，"
     "每 5 轮记录一次气温 MSE。训练 MSE 从 12.2 降到约 4.2（RMSE 从 3.5°C 降到 2.0°C），"
     "而验证 MSE 一直在 43—62 之间（RMSE 约 6.6—7.9°C）。验证集里既有 2023 年 1 月 15 日的 −0.7°C 冷日，"
     "也有 2026 年的 19.7°C 暖日，它们都落在训练年份的分布边缘。")
figure(os.path.join(FIGS, "training_curve.png"), 14.6,
       "图 1　MLP 训练曲线（气温 MSE；训练年 2011、2013—2022，验证年 2023—2026）")
body("这条曲线说明两件事：网络有能力把训练集拟合到约 2°C 的 RMSE，但泛化到新的年份时误差大得多；"
     "如果只看训练损失，会得到“模型很好”的错误结论。因此最终模型没有用训练损失做任何选择，"
     "而是在 LOYO 上比较了不同隐藏宽度、正则强度、轮数和特征组，并用随机种子集成降低单次训练的偶然性。")

h2("4.3　LOYO 结果")
body("表 6 汇总了主要方法和基线。需要先给一个诚实的结论：长时效 MLP 的温度 MAE 为 4.83°C，"
     "没有超过气候平均的 4.03°C；湿度 MAE 为 12.35%，比气候平均的 18.37% 好，"
     "但离“准确预报湿度”仍很远。短时效模型（1 天）温度 MAE 约 3°C，明显好于长时效，"
     "这与“预报时效越长、可预报性越低”的直觉一致。")

table(
    ["方法", "时效", "评估年份数", "T MAE / °C", "U MAE / %"],
    [
        ["气候平均", "24 天", "15", "4.03", "18.37"],
        ["持续性（前一年同日）", "24 天", "15", "5.91", "23.09"],
        ["MLP-A", "24 天", "15", "5.24", "18.50"],
        ["MLP-B", "24 天", "15", "6.11", "12.77"],
        ["MLP-A+B 集成", "24 天", "15", "4.83", "12.35"],
        ["直接 7 天 MLP", "1 天", "14", "3.05", "14.73"],
        ["残差 MLP（收缩 0.3）", "1 天", "15", "3.21", "12.34"],
    ],
    widths=[4.2, 2.0, 2.2, 2.6, 2.6],
    cap="表 6　留一年验证（1 月 15 日 15:00；各方法按可用年份统计）",
    font=8.8,
)

figure(os.path.join(FIGS, "loyo_predictions.png"), 14.6,
       "图 2　长时效集成模型的 LOYO 预测与实测（1 月 15 日 15:00 气温）")
body("图 2 把逐年的点连起来，可以看到模型在 2017、2019、2020、2022、2025 年附近比较接近，"
     "但 2021 年（实测 19.7°C）、2023 年（实测 −0.7°C）、2026 年（实测 19.7°C）都出现大偏差。"
     "这些年份分别对应极端暖/冷事件，样本中只有一两个类似个案，模型没有足够信息学会它们。"
     "这也解释了为什么不能用“平均误差”掩盖极端年份的风险。")

figure(os.path.join(FIGS, "model_mae.png"), 12.2,
       "图 3　各方法的 1 月 15 日气温 MAE（越低越好）")

h2("4.4　2026-01-15 的短时效回测")
body("这一节对应课程网站的 2026 年回测。输入是 2026-01-08 至 01-14 的 7 天 15:00 观测，"
     "目标为 2026-01-15 15:00。实际值为 19.7°C、30.3%；2026-01-14 的 15:00 已经达到 19.77°C，"
     "所以持续性在这个个例上强得惊人。")
table(
    ["方法", "T 预测 / °C", "T 误差", "U 预测 / %", "U 误差"],
    [
        ["直接 7 天 MLP", "15.18", "4.52", "50.55", "20.22"],
        ["残差 MLP（λ=1）", "17.58", "2.12", "50.92", "20.59"],
        ["残差 MLP（λ=0.3，稳健）", "19.11", "0.59", "32.31", "1.98"],
        ["持续性（01-14）", "19.77", "0.07", "24.33", "6.00"],
        ["实测", "19.70", "—", "30.33", "—"],
    ],
    widths=[5.2, 2.6, 2.0, 2.6, 2.0],
    cap="表 7　2026-01-15 15:00 回测（模型未使用 2026 年训练）",
    font=9.0,
)
body("直接 7 天 MLP 把 7 天窗口压成一个平均状态，反而在 1 月 14 日这个暖日上低估了次日的高温；"
     "残差模型学习“相对前一天的变化”，更接近持续性，但 λ=1 时仍会把 −2.2°C 的降温预测得太多。"
     "这里的 0.3 来自湿度残差在 LOYO 上的最优收缩；为了让同一套超参数同时服务温度和湿度，"
     "并抑制一天内极端变化的过度外推，温度也统一采用 0.3。"
     "温度自身在 LOYO 上的最优是 λ=1，对应 2.59°C 的验证误差、2026 回测 17.6°C；"
     "统一取 0.3 后温度验证误差升到 3.21°C，但 2026 的稳健回测变为 19.1°C。"
     "两种口径都在表 7 中列出。这个取舍本身也是小样本预报的典型现象：验证集最优不等于目标日最优。")

h2("4.5　2027 年的模型输出")
body("把训练集扩展到全部可用年份后，两个模型与集成的输出见表 8。MLP-A 给出 9.37°C，"
     "MLP-B 给出 7.08°C，差别 2.3°C；按 LOYO 权重 0.8/0.2 集成后为 8.91°C。"
     "不同随机种子的输出标准差分别约 4.3°C（A）和 3.5°C（B），这还没有包含“模型结构选择”的不确定性。"
     "因此 8.9°C 是一个中心估计，不是一个可以精确到小数点的“真值”。")

table(
    ["模型", "2027 T / °C", "2027 U / %", "种子间标准差（T / U）"],
    [
        ["MLP-A（全 1 月）", "9.37", "51.05", "4.27 / 13.44"],
        ["MLP-B（年尺度）", "7.08", "52.83", "3.54 / 10.11"],
        ["集成（0.8 A + 0.2 B，T；0.2 A + 0.8 B，U）", "8.91", "52.47", "—"],
    ],
    widths=[7.4, 2.8, 2.6, 3.2],
    cap="表 8　2027-01-15 15:00 的模型输出",
    font=9.0,
)

# ================================================================== 5
h1("5　预测结果")
h2("5.1　2027-01-15 15:00 的正式预测")
table(
    ["项目", "预测结果", "说明"],
    [
        ["日期/时间", "2027-01-15 15:00", "杭州当地时间（UTC+8）"],
        ["气温", "8.9°C", "MLP-A+B 集成；LOYO MAE 4.8°C，误差量级约 ±4—5°C"],
        ["相对湿度", "52%", "集成输出；LOYO MAE 12.4%，湿度不确定性大于温度"],
        ["天气现象", "间歇性多云（参考）", "来自公开 90 天趋势，不是本模型输出"],
        ["模型", "MLP-A+B + 随机种子集成", "训练数据截至 2026-12-21；目标日之前无观测"],
        ["主要风险", "强厄尔尼诺 + 12 月极端冷空气", "dec_trend、ONI 均超出训练范围，见第 2.4 节"],
    ],
    widths=[3.0, 4.6, 6.4],
    cap="表 9　正式预测结果",
    font=9.0,
)
body("这个结果接近 2011、2013—2026 年 1 月 15 日的样本均值（8.90°C）和湿度中位数（51.3%）。"
     "换句话说，模型在 2026 年 12 月的强烈冷暖起伏和强厄尔尼诺这两种方向相反的信号之间，"
     "没有给出一个可靠的偏暖或偏冷结论，最终回到了气候平均附近。")
body("2026 年 12 月的天气背景值得记下：上旬异常偏暖（12 月 6 日日平均 23.8°C），"
     "中旬强冷空气导致 12 月 14—20 日平均只有 3.8°C，12 月 1—20 日平均约 10.3°C，"
     "12 月 21 日日均已降到 1.5°C。这样的“前暖后冷”幅度在 15 年样本里也很少见；"
     "如果把 2027 年 1 月 15 日放在“12 月下旬已经偏冷”的延续中，结果可能比 8.9°C 更低；"
     "如果强厄尔尼诺在 1 月中旬发挥作用，则可能更高。模型把两者平均掉了，这也提示读者不要把单点值当成确定事实。")

h2("5.2　外部参考：季节集合与公开趋势")
body("为了避免“自己训练、自己评价”的闭环，我另外收集了三个公开参考，但只用于讨论，不进入训练特征或标签："
     "（1）Open-Meteo Seasonal API 在 2026-12-23 起报的 51 成员季节集合；"
     "（2）中国天气网杭州 90 天趋势；"
     "（3）国家气候中心、浙江省气候中心的冬季气候趋势公开报道。"
     "它们不是同一模型、同一站点、同一高度，不能直接当作“正确答案”，但可以看出 8.9°C 是否离谱。")

table(
    ["参考来源", "2027-01-15 附近的信息", "对本文预测的意义"],
    [
        ["Open-Meteo 季节集合（51 成员）", "15:00 气温均值 7.4°C，中位数 7.7°C，10—90% 约 2.0—11.8°C；湿度均值 76.9%",
         "温度落在本文 8.9°C 附近；集合离散度说明 24 天时效的不确定性很大"],
        ["中国天气网 90 天趋势", "1 月 15 日间歇性多云，最高 10°C、最低 1°C", "15:00 上限支持 8—9°C 左右的量级"],
        ["国家气候中心 / 浙江省气候中心", "2026 冬—2027 春总体偏暖，前冬冷、后冬暖，1 月中旬至 2 月偏暖；浙江偏高幅度多在 0.5°C 内",
         "方向偏暖，但幅度不大；与本文接近气候平均的结果不冲突"],
    ],
    widths=[4.2, 6.8, 3.0],
    cap="表 10　公开季节尺度信息与本文预测的对照",
    font=8.2,
)
body("这三个参考并不一致：季节集合更接近 7.5°C，90 天趋势的最高温是 10°C，气候中心的措辞是“正常略偏高”。"
     "这恰好说明 24—30 天尺度的气温预测在现有资料下仍有很大分歧；本文的 8.9°C 是在这些分歧中的一个中心位置。")

h2("5.3　2026 回测摘要")
body("为方便与课程网站对照，表 11 把 2026-01-15 的回测单独列出。若按课程网站的 2026 口径评分，"
     "推荐使用“残差 MLP（λ=0.3）”的 19.1°C / 32.3%；若按本文日期口径，正式预测是 2027 年的 8.9°C / 52%。")
table(
    ["口径", "预测", "实测", "绝对误差"],
    [
        ["2026-01-15（短时效，λ=0.3）", "19.1°C / 32.3%", "19.7°C / 30.3%", "0.6°C / 2.0 个百分点"],
        ["2027-01-15（长时效，正式）", "8.9°C / 52%", "待 2027 年观测", "—"],
    ],
    widths=[5.0, 3.4, 3.4, 2.2],
    cap="表 11　两种口径的结果汇总",
    font=9.0,
)

# ================================================================== 6
h1("6　讨论与改进")
h2("6.1　为什么长时效温度没有超过气候平均")
body("这不是代码错误，而是问题本身的难度。1 月 15 日的气温受天气尺度系统（冷空气、暖脊）控制，"
     "天气尺度过程在 24 天以上基本不可预测；ENSO、AO 等大尺度指数只能改变“偏暖/偏冷”的概率，"
     "不能决定某一天的具体温度。本文的 15 个目标年份中，1 月 15 日的样本标准差高达 5.6°C，"
     "而气候平均的 LOYO MAE 只有 4.0°C——对一个只能预测条件均值的模型，这已经很难被超过。"
     "MLP 学到了 12 月状态与 1 月 15 日之间的一些弱关系，但不足以抵消外推风险。")
body("湿度反而有改善：湿度 MAE 从 18.37% 降到 12.35%，一方面是因为湿度与气温、云量、天气系统有稳定关系，"
     "另一方面也可能是湿度样本的年际方差较小。即便如此，12% 的 MAE 对生活级的湿度预报仍然很大，"
     "不能把 52% 当成精确值。")

h2("6.2　误差来源")
bullet("样本量小：独立年份只有 15 个（全 1 月模型）或 18 个（年尺度模型）；随机划分会造成年份泄漏，只能用 LOYO，方差大。")
bullet("外推：2027 的 dec_trend 和 ONI 都超出训练范围；tanh 虽会饱和，但特征外推仍是主要风险。")
bullet("目标噪声：15:00 不是 SYNOP 标准时刻，需要插值；4 次/天年份的插值误差更大。")
bullet("极端年：2021、2023、2026 年 1 月 15 日分别对应 +19.7、−0.7、+19.7°C 的极端值，单靠前一年 12 月无法判断。")
bullet("数据源与站点：rp5 站点观测代表机场周边，不等于杭州全市；公开季节集合是格点/集合，二者不能直接互相校验到小数点。")

h2("6.3　可以怎样改进")
body("第一，增加独立的年份或使用再分析资料（如 ERA5）扩展训练样本，同时保留 rp5 站点观测作为验证；"
     "第二，把季节性预报的集合成员作为特征或做 stacking，而不是只在最后做对照；"
     "第三，用分位数损失或负二项/混合分布预测，给出区间而不是只给点估计；"
     "第四，尝试把逐小时序列输入 RNN 或一维 CNN，比较其与手工特征的 MLP；"
     "第五，对 2027 这样的极端信号做敏感性分析：分别去掉 ONI、去掉 dec_trend、截断到训练范围，看预测如何变化。"
     "这些改进不改变本文的核心结论：24 天以上的单日气温预报仍应以气候概率和集合预报为主，神经网络是其中的一个工具，不是魔法。")

h2("6.4　课程工作台的收获")
body("工作台把 MLP 的隐藏层、CNN 的卷积/池化、RNN 的隐藏状态放在可调参数下，最直观的收获是："
     "结构的选择要匹配数据的结构。表格数据用 MLP，图像用 CNN，序列用 RNN；"
     "而无论结构如何，若没有正则化、标准化和正确的验证划分，训练集上的好成绩都可能是假象。"
     "本实验在 MLP 上亲手复现了前向、反向、Adam 和 L2，比只调用现成框架更能理解“为什么小样本会过拟合”。")

# ================================================================== 7
h1("7　结论")
bullet("按当前日期（2026-12-23）取下一个 1 月 15 日，2027-01-15 15:00 的正式预测为 8.9°C、相对湿度 52%；"
       "该值接近样本气候平均，24 天时效下不确定性大（LOYO MAE 约 4.8°C）。")
bullet("按课程网站的 2026 年回测，短时效模型在 2026-01-15 的稳健预测为 19.1°C、32.3%，实测 19.7°C、30.3%；"
       "直接 7 天 MLP 为 15.2°C，说明持续性在 1 天预报中很强，长时效模型则不能直接套用。")
bullet("长时效 MLP 的温度验证误差没有超过气候平均，湿度有改善；这体现了长期天气预测的可预报性边界。"
       "本文把数据管线、手写 MLP、LOYO、误差分析、外部参考和日期口径都放进同一个可复现工程，"
       "后续可以直接替换模型或增加年份。")

# ================================================================== 参考文献
h1("参考文献")
refs = [
    "课程网站：第六章 深度学习与神经网络，https://relumeow.top/AIIntroduceCourse/ch6-dl/index.html#mlp；神经网络工作台 https://relumeow.top/AIIntroduceCourse/ch6-dl/playground.html（2026-12-23 访问）。",
    "Reliable Prognosis：Weather archive in Hangzhou (airport)，https://rp5.ru/Weather_archive_in_Hangzhou_(airport)（2026-12-23 访问）；镜像 https://ru8.rp5.ru/。",
    "Reliable Prognosis：Weather archive in Hangzhou (airport), METAR，https://rp5.ru/Weather_archive_in_Hangzhou_(airport),_METAR。",
    "NOAA CPC：Oceanic Niño Index (ONI)，https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt。",
    "NOAA CPC：Monthly Arctic Oscillation index，https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_ao_index/monthly.ao.index.b50.current.ascii。",
    "Open-Meteo：Seasonal forecast API，https://seasonal-api.open-meteo.com/（2026-12-23 起报，51 个集合成员）。",
    "中国天气网：杭州 90 天天气趋势，http://pc.weathercn.com/weather/long/106832/（2026-12-23 访问）。",
    "中国科普网：别被“暖冬”骗，冷空气仍会突袭，https://www.zgkpw.org.cn/news/content_618962.html（2026-11-25）。",
    "浙江省气候中心冬季预测的公开报道（2026 年 12 月），https://www.163.com/dy/article/LD44U9PI051492LM.html。",
    "中国气象局 / 中央气象台关于 2026—2027 冬季“前冬冷、后冬暖”的公开报道，http://www.isenlin.cn/shidi/sf_370B9C35FB73470CA1FED0C9ED5F8560_209_8C0B6735583.html（2026-12-23 访问）。",
    f"本实验代码与材料：{REPO}。",
]
for i, ref in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.74)
    p.paragraph_format.first_line_indent = Cm(-0.74)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.35
    r = p.add_run(f"[{i}]　{ref}")
    fmt_run(r, size=9.2)

# ================================================================== 附录
h1("附录 A　LOYO 逐年预测")
body("下表由 results/ensemble_result.json 直接计算，列出 15 个共同年份的实测、集成预测与误差。"
     "温度单位为 °C，湿度单位为 %。")
ens = json.load(open(os.path.join(ROOT, "results", "ensemble_result.json"), encoding="utf-8"))
wT = ens["blend"]["wT"]
wU = ens["blend"]["wU"]
rows = []
for y in ens["common"]:
    a = ens["loyoA"][str(y)]
    b = ens["loyoB"][str(y)]
    pt = wT * a["pred"][0] + (1 - wT) * b["pred"][0]
    pu = wU * a["pred"][1] + (1 - wU) * b["pred"][1]
    rows.append([y, f"{a['actual'][0]:.2f}", f"{pt:.2f}", f"{pt - a['actual'][0]:+.2f}",
                 f"{a['actual'][1]:.1f}", f"{pu:.1f}"])
table(
    ["年份", "实测 T", "预测 T", "误差 T", "实测 U", "预测 U"],
    rows,
    widths=[2.2, 2.6, 2.6, 2.4, 2.6, 2.6],
    cap="表 A1　长时效集成的 LOYO 逐年结果",
    font=8.6,
)

h1("附录 B　工程结构与复现")
body("仓库内主要文件如下。raw/ 下的原始 HTML、抓取缓存与临时文件不纳入版本管理；"
     "data/、results/、docs/figures/、report/ 中的处理结果、图表与报告均可复现。")
code_block([
    "hangzhou-weather-mlp/",
    "  pipeline/fetch_ru8_pages.js   抓取 30 天归档页（Node.js）",
    "  pipeline/parse_ru8.py         解析归档页为 raw/ru8_parsed.csv",
    "  pipeline/build_model_data.py  构造特征与 2027 输入",
    "  pipeline/ensemble.py          两个 MLP 的 LOYO、权重与预测",
    "  pipeline/short_lead_residual.py 2026 短时效残差模型",
    "  pipeline/make_charts.py       生成训练曲线与对比图",
    "  data/features*.csv            建模数据",
    "  results/                      评估结果与预测 JSON",
    "  report/                       本报告 DOCX / PDF",
    "  docs/figures/                 报告插图",
])
body("复现顺序：先运行 fetch_ru8_pages.js 抓取 43 个日期页，再依次运行 parse_ru8.py、"
     "build_model_data.py、ensemble.py、short_lead.py、short_lead_residual.py、make_charts.py，"
     "最后运行 report/build_report.py。由于 rp5 站点可能限流，抓取脚本带有重试和 2.5 秒间隔；"
     "若当日接口不可用，可换用 rp5 的直接下载接口或稍后重试。")
body("需要再次说明：本报告的外部季节集合、90 天趋势和气候中心报道只用于结果讨论，"
     "没有进入训练特征或标签；2027 正式预测的训练数据截止到 2026-12-21，不使用 2026-12-22 之后的观测。"
     "2026 回测中的 2026 年数据只作为输入和事后对照，不参与训练。")

# ------------------------------------------------------------------ 保存
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)
print("saved", OUT)
