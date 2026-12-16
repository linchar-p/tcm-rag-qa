# -*- coding: utf-8 -*-
# 作用：开题答辩 PPT 第 9 页数据口径修正（幻觉密度、题数、覆盖率/ROUGE-L）
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/revise_ppt_p9.py
# 产物：outputs/开题答辩PPT_2026-12-16_口径修正版.pptx（不覆盖桌面原件）
import os
from pptx import Presentation
from pptx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "开题答辩PPT_2026-12-16_口径修正版.pptx")
prs = Presentation(os.path.join(BASE, "outputs", "开题答辩PPT_改前备份_2026-12-16.pptx"))


def find(slide, needle):
    hits = [sh for sh in slide.shapes if sh.has_text_frame and needle in sh.text_frame.text]
    assert len(hits) == 1, "「%s」命中 %d 个" % (needle, len(hits))
    return hits[0]


def set_para(p, text):
    runs = p.runs
    assert runs, "空段落无法替换"
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


s = prs.slides[8]

# 1) 标题：修正题数口径（原「同一 120 题口径」与 R2 的 358 题不符）
set_para(find(s, "阶段成果：同一 120 题口径").text_frame.paragraphs[0],
         "阶段成果：分阶段质量改善（口径见页脚）")

# 2) 副标题：删掉「六项指标全部朝预期方向」这一无统一口径的概括
set_para(find(s, "六项指标全部朝预期方向变化").text_frame.paragraphs[0],
         "R0 → R1 → R2：覆盖率、ROUGE-L 与截断率均朝预期方向变化，最大改善来自 R1 修复回答塌缩。")

# 3) R2 卡片：换成实验总表 358 题口径；幻觉密度用早期日志的长度校正绝对值（有据可查）
set_para(find(s, "覆盖率 → 0.389").text_frame.paragraphs[0],
         "覆盖率 → 0.3815，ROUGE-L → 24.52；长度校正幻觉密度 9.89 → 6.38/千字。")

# 4) 页脚注：写清题数口径与数值来源，去掉「×20、÷20 仅为同图量纲」的旧说明
set_para(find(s, "ROUGE-L÷100、答案长度÷1000").text_frame.paragraphs[0],
         "注：R0/R1 为 120 题、R2 起为 358 题；覆盖率与 ROUGE-L 取自实验总表，幻觉密度取自早期日志的长度校正口径；量纲仅作同图缩放。")

# 5) 图表缓存值：R2 三个冲突点 + 三系列的幻觉密度列（改为长度校正口径 9.89/6.85/6.38 ÷20）
chart_shape = [sh for sh in s.shapes if getattr(sh, "has_chart", False)]
assert len(chart_shape) == 1
chart = chart_shape[0].chart
sers = chart._chartSpace.findall(".//" + qn("c:ser"))
assert len(sers) == 3, len(sers)
# 每个系列 numCache 的 6 个数值：ROUGE-L÷100 / 覆盖率 / 长度÷1000 / 截断率 / 幻觉密度÷20 / 引用率×100
series_updates = [
    ["0.2295", "0.2218", "0.0649", "0.4750", "0.4945", "0"],       # R0: 9.89/20
    ["0.2410", "0.3728", "0.2311", "0.0083", "0.3425", "0.83"],    # R1: 6.85/20
    ["0.2452", "0.3815", "0.2220", "0.0028", "0.3190", "0.83"],    # R2: 6.38/20
]
for ser, new_vals in zip(sers, series_updates):
    vals = ser.findall(".//" + qn("c:numCache") + "/" + qn("c:pt") + "/" + qn("c:v"))
    assert len(vals) == 6, len(vals)
    for v, nv in zip(vals, new_vals):
        v.text = nv

prs.save(OUT)
print("已生成", OUT)

# 校验：重新读回确认
p2 = Presentation(OUT)
t = "\n".join(sh.text_frame.text for sh in p2.slides[8].shapes if sh.has_text_frame)
for key in ["0.3815", "24.52", "9.89", "6.38", "120 题", "358 题"]:
    print("CHECK", key, key in t)
print("BAD 14.43:", "14.43" in t, "| BAD 0.389:", "0.389" in t, "| BAD 24.93:", "24.93" in t)
c2 = [sh.chart for sh in p2.slides[8].shapes if getattr(sh, "has_chart", False)][0]
print("R2 chart:", [pt.text for pt in c2._chartSpace.findall(".//" + qn("c:ser"))[2].findall(".//" + qn("c:numCache") + "/" + qn("c:pt") + "/" + qn("c:v"))])
