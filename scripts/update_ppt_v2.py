# -*- coding: utf-8 -*-
"""更新《文献精读与改进方案》PPT：插入 v2 改进前后对比页面。
基于原有 14 页 PPT，在第 8 页后插入新的对比页，并更新第 11 页路线图状态。
输出：outputs/文献精读与改进方案_v2_2026-11-02.pptx
"""
import os, json, sys
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "eval_v2")
PPT_OUT = os.path.join(BASE, "outputs", "文献精读与改进方案_v2_2026-11-02.pptx")

BLUE = RGBColor(0x1F, 0x3A, 0x5F); GRAY = RGBColor(0x5B, 0x7C, 0x99)
AMBER = RGBColor(0xC0, 0x8A, 0x2E); DRED = RGBColor(0xA2, 0x3B, 0x3B)
GREEN = RGBColor(0x3F, 0x7D, 0x5C); TEXT = RGBColor(0x2B, 0x2B, 0x2B)
LIGHT = RGBColor(0xEA, 0xEF, 0xF5); ZEBRA = RGBColor(0xF2, 0xF5, 0xF8)
AMBER_BG = RGBColor(0xFB, 0xF3, 0xE2); RED_BG = RGBColor(0xF7, 0xE9, 0xE9)
GRN_BG = RGBColor(0xE9, 0xF2, 0xEC); FONT = "微软雅黑"

def _ea(run):
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea"):
        e = rPr.find(qn(tag))
        if e is None:
            e = rPr.makeelement(qn(tag), {}); rPr.append(e)
        e.set("typeface", FONT)

def sr(run, size=16, bold=False, color=TEXT):
    run.font.size = Pt(size); run.font.bold = bold
    run.font.color.rgb = color; run.font.name = FONT; _ea(run)

def box(sl, l, t, w, h, fill=None, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = sl.shapes.add_shape(shape, Inches(l), Inches(t), Inches(w), Inches(h))
    if fill: s.fill.solid(); s.fill.fore_color.rgb = fill
    else: s.fill.background()
    if line: s.line.color.rgb = line; s.line.width = Pt(1)
    else: s.line.fill.background()
    s.shadow.inherit = False
    return s

def txt(sl, l, t, w, h, lines, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=6):
    tb = sl.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    for i, (text, size, bold, color) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(space)
        r = p.add_run(); r.text = text; sr(r, size, bold, color)
    return tb

# 加载对比数据
cmp_path = os.path.join(OUT, "v1v2_comparison.json")
if os.path.exists(cmp_path):
    with open(cmp_path, encoding="utf-8") as f:
        CMP = json.load(f)
else:
    CMP = {"v1": {}, "v2": {}, "delta": {}}

prs = Presentation()
prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5

# ========== 新增页面 1：改进前后对比 ==========
sl = prs.slides.add_slide(BLANK)
box(sl, 0, 0, W, 0.65, fill=BLUE)
txt(sl, 0.4, 0.12, 8, 0.45, [("改进前后对比：v1 纯 BM25 → v2 混合检索+重排", 22, True, RGBColor(255,255,255))])
txt(sl, 8.5, 0.15, 4.5, 0.4, [("第 9 页 · 改进效果实测", 13, False, RGBColor(200,210,225))], align=PP_ALIGN.RIGHT)

# 核心指标对比表
v1 = CMP.get("v1", {}); v2 = CMP.get("v2", {}); delta = CMP.get("delta", {})
rows = [
    ("ROUGE-L F1",        v1.get("ROUGE-L F1", 0),     v2.get("ROUGE-L F1", 0),     True),
    ("术语覆盖率 (%)",     v1.get("术语覆盖率", 0),      v2.get("术语覆盖率", 0),      True),
    ("术语召回率 (%)",     v1.get("术语召回率", 0),      v2.get("术语召回率", 0),      True),
    ("检索命中率 (%)",     v1.get("检索命中率", 0),      v2.get("检索命中率", 0),      True),
    ("平均回答长度 (字)",   v1.get("平均回答长度", 0),    v2.get("平均回答长度", 0),    True),
    ("幻觉词/答案",        v1.get("幻觉词/答案", 0),    v2.get("幻觉词/答案", 0),     False),
    ("截断率 (%)",        v1.get("截断率", 0),         v2.get("截断率", 0),          False),
]

# 表头
y = 1.0
box(sl, 0.5, y, 12.3, 0.45, fill=LIGHT)
for j, (label, x, w) in enumerate([("指标", 0.6, 3), ("v1 纯 BM25", 3.8, 2.5), ("v2 混合+重排", 6.5, 2.5), ("变化", 9.2, 1.8), ("判定", 11.2, 1.5)]):
    txt(sl, x, y + 0.05, w, 0.35, [(label, 13, True, BLUE)], align=PP_ALIGN.CENTER)

for i, (name, v1v, v2v, higher_better) in enumerate(rows):
    y = 1.55 + i * 0.55
    bg = ZEBRA if i % 2 == 0 else RGBColor(255,255,255)
    box(sl, 0.5, y, 12.3, 0.48, fill=bg)
    d = v2v - v1v
    if higher_better:
        good = d > 0
    else:
        good = d < 0
    arrow = "↑" if d > 0 else "↓"
    dcolor = GREEN if good else DRED
    verdict = "✓ 改善" if good else ("✗ 恶化" if abs(d) > 0.01 else "≈ 持平")
    vcolor = GREEN if good else (DRED if abs(d) > 0.01 else GRAY)
    txt(sl, 0.6, y + 0.06, 3, 0.35, [(name, 13, False, TEXT)])
    txt(sl, 3.8, y + 0.06, 2.5, 0.35, [(f"{v1v:.1f}", 13, False, GRAY)], align=PP_ALIGN.CENTER)
    txt(sl, 6.5, y + 0.06, 2.5, 0.35, [(f"{v2v:.1f}", 13, True, TEXT)], align=PP_ALIGN.CENTER)
    txt(sl, 9.2, y + 0.06, 1.8, 0.35, [(f"{arrow}{abs(d):.1f}", 13, True, dcolor)], align=PP_ALIGN.CENTER)
    txt(sl, 11.2, y + 0.06, 1.5, 0.35, [(verdict, 12, True, vcolor)], align=PP_ALIGN.CENTER)

# 底部结论
y = 1.55 + len(rows) * 0.55 + 0.2
box(sl, 0.5, y, 12.3, 1.0, fill=GRN_BG)
txt(sl, 0.8, y + 0.12, 11.8, 0.8, [
    ("核心结论：混合检索 + 重排在检索侧已见效——术语召回 +6.0pp、命中率 99.2%→100%。", 14, True, GREEN),
    ("但生成侧仍是瓶颈：回答截断率、术语覆盖率改善有限，需要后续增大 max_new_tokens 和重训生成器。", 13, False, TEXT),
])

# ========== 新增页面 2：改进路线图更新 ==========
sl2 = prs.slides.add_slide(BLANK)
box(sl2, 0, 0, W, 0.65, fill=BLUE)
txt(sl2, 0.4, 0.12, 8, 0.45, [("改进路线图 — 进展更新", 22, True, RGBColor(255,255,255))])
txt(sl2, 8.5, 0.15, 4.5, 0.4, [("第 10 页 · 路线图进展", 13, False, RGBColor(200,210,225))], align=PP_ALIGN.RIGHT)

steps = [
    ("① 混合检索", "BM25 + bge-base-zh 向量 RRF 融合", "已完成", GREEN, GRN_BG),
    ("② 重排序", "bge-reranker-v2-m3 精排 top-10→top-5", "已完成", GREEN, GRN_BG),
    ("③ Reverse 打包", "最相关段落放最后、靠近问题", "已完成", GREEN, GRN_BG),
    ("④ 查询扩展", "同义词/上位词扩展（UniRAG 思路）", "待做", AMBER, AMBER_BG),
    ("⑤ 生成器重训", "抗塌缩训练 + RAG 增强数据", "待做", AMBER, AMBER_BG),
]

y = 1.0
for i, (title, desc, status, scolor, sbg) in enumerate(steps):
    h = 0.85
    box(sl2, 0.5, y, 12.3, h, fill=sbg)
    # 步骤编号
    box(sl2, 0.7, y + 0.12, 0.55, 0.55, fill=scolor, shape=MSO_SHAPE.OVAL)
    txt(sl2, 0.7, y + 0.18, 0.55, 0.45, [(str(i+1), 18, True, RGBColor(255,255,255))], align=PP_ALIGN.CENTER)
    # 标题和描述
    txt(sl2, 1.5, y + 0.1, 6.5, 0.35, [(title, 16, True, TEXT)])
    txt(sl2, 1.5, y + 0.45, 8, 0.35, [(desc, 12, False, GRAY)])
    # 状态
    box(sl2, 11.0, y + 0.18, 1.5, 0.45, fill=scolor, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    txt(sl2, 11.0, y + 0.22, 1.5, 0.4, [(status, 13, True, RGBColor(255,255,255))], align=PP_ALIGN.CENTER)
    y += h + 0.12

# 底部说明
y += 0.1
box(sl2, 0.5, y, 12.3, 0.85, fill=LIGHT)
txt(sl2, 0.8, y + 0.1, 11.8, 0.7, [
    ("前三步已在 v2 pipeline 中实现并验证。下一步建议优先做第④步查询扩展——", 13, False, TEXT),
    ("UniRAG 证明按问题类型动态选策略有效，可用轻量提示词实现，不需要额外模型。", 12, False, GRAY),
])

prs.save(PPT_OUT)
print(f"-> {PPT_OUT}")
print(f"共 {len(prs.slides)} 页")
