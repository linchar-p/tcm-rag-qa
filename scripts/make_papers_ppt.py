# -*- coding: utf-8 -*-
"""生成《文献精读与改进方案》PPT（14 页）
论文：Wang et al. 2024 (EMNLP) / Li et al. 2025 (ACL) UniRAG
实测：outputs/eval_v2/*.jsonl、data/data_stats.json
"""
import os, sys, base64
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(BASE, "outputs", "ppt_papers")
OUT = os.path.join(BASE, "outputs", "文献精读与改进方案_2026-11-02.pptx")

BLUE = RGBColor(0x1F, 0x3A, 0x5F); GRAY = RGBColor(0x5B, 0x7C, 0x99)
AMBER = RGBColor(0xC0, 0x8A, 0x2E); DRED = RGBColor(0xA2, 0x3B, 0x3B)
GREEN = RGBColor(0x3F, 0x7D, 0x5C); TEXT = RGBColor(0x2B, 0x2B, 0x2B)
LIGHT = RGBColor(0xEA, 0xEF, 0xF5); ZEBRA = RGBColor(0xF2, 0xF5, 0xF8)
AMBER_BG = RGBColor(0xFB, 0xF3, 0xE2); RED_BG = RGBColor(0xF7, 0xE9, 0xE9)
GRN_BG = RGBColor(0xE9, 0xF2, 0xEC); FONT = "微软雅黑"

prs = Presentation()
prs.slide_width = Inches(13.333); prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5


def _ea(run):
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea"):
        e = rPr.find(qn(tag)) if False else None
    from pptx.oxml.ns import qn
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea"):
        e = rPr.find(qn(tag))
        if e is None:
            e = rPr.makeelement(qn(tag), {}); rPr.append(e)
        e.set("typeface", FONT)


def sr(run, size=16, bold=False, color=TEXT):
    run.font.size = Pt(size); run.font.bold = bold
    run.font.color.rgb = color; run.font.name = FONT; _ea(run)


def box(sl, l, t, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE):
    s = sl.shapes.add_shape(shape, Inches(l), Inches(t), Inches(w), Inches(h))
    if fill: s.fill.solid(); s.fill.fore_color.rgb = fill
    else: s.fill.background()
    if line: s.line.color.rgb = line; s.line.width = Pt(0.75)
    else: s.line.fill.background()
    s.shadow.inherit = False
    return s


def txt(sl, l, t, w, h, lines, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=6):
    tb = sl.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0.01)
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(space)
        if isinstance(ln, str):
            r = p.add_run(); r.text = ln; sr(r, 16, False, TEXT)
        else:
            t_, s_, b_, c_ = ln
            r = p.add_run(); r.text = t_; sr(r, s_, b_, c_)
    return tb


def head(sl, title, num=None, sub=None):
    txt(sl, 0.62, 0.28, 12.1, 0.66, [(title, 26, True, BLUE)])
    if sub:
        txt(sl, 0.62, 0.88, 12.1, 0.34, [(sub, 13, False, GRAY)])
        box(sl, 0.64, 1.22, 12.05, 0.028, fill=BLUE)
        y = 1.38
    else:
        box(sl, 0.64, 0.96, 12.05, 0.028, fill=BLUE)
        y = 1.14
    if num:
        txt(sl, 12.3, 6.92, 0.75, 0.4, [(str(num), 12, False, GRAY)], align=PP_ALIGN.RIGHT)
    return y


def bullets(sl, items, l=0.72, t=1.3, w=11.9, size=16, gap=9, line=1.0):
    lines = []
    for it in items:
        if isinstance(it, tuple): lines.append(it)
        else: lines.append(("• " + it, size, False, TEXT))
    tb = sl.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(0.4 * len(items) + .3))
    tf = tb.text_frame; tf.word_wrap = True
    for i, (t_, s_, b_, c_) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        r = p.add_run(); r.text = t_; sr(r, s_, b_, c_)
    return tb


def table(sl, data, l, t, w, h, widths, fs=12, hfs=12.5, row_h=None):
    rows, cols = len(data), len(data[0])
    gt = sl.shapes.add_table(rows, cols, Inches(l), Inches(t), Inches(w), Inches(h))
    tbl = gt.table; tbl.first_row = True; tbl.horz_banding = False
    for j, cw in enumerate(widths): tbl.columns[j].width = Inches(cw)
    for i in range(rows):
        tbl.rows[i].height = Inches(row_h if row_h else h / rows)
        for j in range(cols):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.07)
            c.margin_top = c.margin_bottom = Inches(0.035)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            c.fill.fore_color.rgb = BLUE if i == 0 else (ZEBRA if i % 2 == 0 else RGBColor(0xFF, 0xFF, 0xFF))
            tf = c.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
            r = p.add_run(); r.text = str(data[i][j])
            sr(r, hfs if i == 0 else fs, i == 0, RGBColor(0xFF, 0xFF, 0xFF) if i == 0 else TEXT)
    return tbl


def card(sl, l, t, w, h, term, desc, c=BLUE, bg=LIGHT, ts=14, ds=11.5):
    box(sl, l, t, w, h, fill=bg)
    box(sl, l, t, 0.055, h, fill=c)
    txt(sl, l + 0.16, t + 0.09, w - 0.28, 0.32, [(term, ts, True, c)])
    txt(sl, l + 0.16, t + 0.42, w - 0.28, h - 0.5, [(desc, ds, False, TEXT)])


def pic(sl, name, l, t, w):
    p = os.path.join(FIG, name)
    sl.shapes.add_picture(p, Inches(l), Inches(t), width=Inches(w))


def note(sl, text, l=0.72, t=6.28, w=11.9, c=GRAY, bg=None, h=0.62, size=13):
    if bg: box(sl, l - 0.1, t - 0.08, w + 0.2, h, fill=bg)
    txt(sl, l, t, w, h, [(text, size, True, c)])


# ============ 1 封面 ============
s = prs.slides.add_slide(BLANK)
box(s, 0, 0, W, 0.14, fill=BLUE)
box(s, 0, H - 0.14, W, 0.14, fill=BLUE)
txt(s, 1.0, 1.85, 11.3, 0.9, [("文献精读与改进方案", 38, True, BLUE)], align=PP_ALIGN.CENTER)
txt(s, 1.0, 2.78, 11.3, 0.9,
    [("《Searching for Best Practices in RAG》与《UniRAG》的方法对照、现状差距与改进路线", 17, False, GRAY)],
    align=PP_ALIGN.CENTER)
txt(s, 1.0, 3.62, 11.3, 0.5,
    [("—— 基于 RAG 的中医药知识智能问答系统 ——", 15, False, BLUE)], align=PP_ALIGN.CENTER)
box(s, 5.57, 4.42, 2.2, 0.022, fill=AMBER)
txt(s, 1.0, 4.72, 11.3, 1.0,
    [("汇报人：〔姓名〕      导师：〔导师〕      日期：2026-11-02", 15, False, TEXT),
     ("本次汇报所有「我方」数字均为本项目实测（358 题开放问答 + 800 题 TCMQA 选择题）", 12, False, GRAY)],
    align=PP_ALIGN.CENTER, space=10)

# ============ 2 三个问题 ============
s = prs.slides.add_slide(BLANK); y = head(s, "本次汇报要回答的三个问题", 2)
qs = [("Q1", "这两篇论文各自解决了 RAG 的什么问题？",
       "Wang et al. 2024 (EMNLP)：把 RAG 拆成 7 个模块，系统对比每个模块的选型，给出两套「最佳配方」。\n"
       "Li et al. 2025 (ACL, UniRAG)：解决「查询怎么写才检得到」——用一个模型同时做查询增强与向量编码，并自适应选择增强策略。", BLUE),
      ("Q2", "它们的结论在我们的系统上成立吗？",
       "用同一套评测（358 题 + 800 题）对照论文结论，逐条核验：哪些我们已经具备、哪些缺失、缺失造成多大损失。", AMBER),
      ("Q3", "我们下一步具体改什么？改多少？怎么验证？",
       "给出五步改进路线（按投入产出排序），每步标注论文依据、预期影响、实测成本与验收指标。", GREEN)]
yy = y + 0.12
for tag, q, a, c in qs:
    box(s, 0.72, yy, 11.9, 1.55, fill=LIGHT)
    box(s, 0.72, yy, 0.06, 1.55, fill=c)
    txt(s, 0.92, yy + 0.12, 0.85, 0.5, [(tag, 22, True, c)])
    txt(s, 1.75, yy + 0.14, 10.6, 0.42, [(q, 17, True, BLUE)])
    txt(s, 1.75, yy + 0.62, 10.6, 0.85, [(a, 12.5, False, TEXT)])
    yy += 1.72
note(s, "为什么要读这两篇：它们不是「又两个新方法」，而是两张「方法地图」——一张告诉你 RAG 每个环节该怎么选，一张告诉你查询侧该怎么写。",
     t=6.62, c=BLUE, bg=RGBColor(0xF7, 0xF9, 0xFB), h=0.55, size=12.5)

# ============ 3 术语速查 ============
s = prs.slides.add_slide(BLANK); y = head(s, "名词速查：读懂后面两页需要的关键术语", 3,
                                          "每个术语先给一句话通俗解释，再给论文中的对应模块")
terms = [("RAG 检索增强生成", "先从知识库检索相关片段，再把片段塞进提示词让大模型照着写。本质是「开卷考试」，用外部知识替代死记硬背。"),
         ("召回 Retrieval", "从几万个段落里挑出最相关的若干条。我方用 BM25（按词频与稀有度打分，纯关键词匹配）。"),
         ("重排 Reranking", "召回阶段粗筛 Top-10，再用一个更精细的模型重新打分排序，只把最相关的 3 条交给大模型。"),
         ("查询改写 Rewriting", "把用户的口语化提问改写成更好检索的形式，例如「我睡不着」→「失眠的中医辨证与常用方剂」。"),
         ("HyDE 假设文档", "让大模型先凭问题「编」一段假想答案，用这段假想答案去检索相似真文档——用答案去找文档。"),
         ("查询分解 Decomposition", "把一个复杂问题拆成若干子问题，分别检索再合并结果。"),
         ("对比学习 Contrastive", "训练编码器：让「问题-正确文档」向量靠近、「问题-错误文档」向量推远。InfoNCE 是其常用损失函数。"),
         ("忠实度 Faithfulness", "答案中的每句话能否在检索到的资料里找到依据——衡量「有没有胡说」的关键指标。")]
cw, ch = 2.92, 1.95
for i, (t_, d_) in enumerate(terms):
    l = 0.72 + (i % 4) * 3.02
    t = y + 0.14 + (i // 4) * 2.12
    card(s, l, t, cw, ch, t_, d_, c=BLUE if i % 2 == 0 else GRAY, ts=13, ds=11)
box(s, 0.72, 5.42, 11.9, 1.18, fill=AMBER_BG); box(s, 0.72, 5.42, 0.06, 1.18, fill=AMBER)
txt(s, 0.95, 5.5, 11.5, 0.3, [("三个容易搞混的地方（答辩常被问到）", 13.5, True, AMBER)])
mis = [("召回 ≠ 回答", "召回只负责把相关段落找出来；答得好不好是另一回事——这正是我们要「分层评估」的原因"),
       ("重排 ≠ 再检索", "重排不扩大候选范围，只把已召回的 10 条重新排序、取前 3 条"),
       ("忠实 ≠ 正确", "模型可能忠实于一段错误的证据；所以还要单独评估事实正确性与安全性")]
for i, (a, b) in enumerate(mis):
    l = 0.95 + i * 3.85
    txt(s, l, 5.82, 3.6, 0.26, [(a, 12, True, BLUE)])
    txt(s, l, 6.08, 3.6, 0.48, [(b, 10, False, TEXT)])
note(s, "术语都只用上面这一句话理解即可；论文里的英文缩写（如 BM25、HyDE、EM、InfoNCE）后面不再重复解释。",
     t=6.72, c=GRAY, size=11.5)

# ============ 4 论文一工作流 ============
s = prs.slides.add_slide(BLANK); y = head(s, "论文一：王等人（2024）把 RAG 拆成七个模块", 4,
                                          "Wang et al., Searching for Best Practices in Retrieval-Augmented Generation, EMNLP 2024（复旦大学）")
mods = [("① 查询分类", "Query Classification", "判断这问题需不需要检索", "15 类任务标注 11.1 万条训练分类器"),
        ("② 文档切块", "Chunking", "把长文档切成可检索的小段", "句级切分；块大小 / 切法 / 元数据"),
        ("③ 向量化", "Embedding", "把问题和段落都变成向量", "LLM-Embedder 等，衡量语义相似度"),
        ("④ 检索", "Retrieval", "取回 Top-k 相关段落", "BM25 稀疏 / 向量稠密 / 混合 / +HyDE"),
        ("⑤ 重排", "Reranking", "精排后再交给生成器", "monoT5（准）/ TILDEv2（快）"),
        ("⑥ 重打包", "Repacking", "组织片段顺序与结构", "sides / forward / reverse"),
        ("⑦ 摘要压缩", "Summarization", "压缩上下文去冗余", "Recomp / LongLLMLingua")]
ours = [("✗ 缺失", DRED), ("✓ 已实现", GREEN), ("✗ 缺失", DRED), ("✓ 仅纯 BM25", AMBER),
        ("✗ 缺失", DRED), ("✗ 缺失", DRED), ("✗ 缺失", DRED)]
bw = 1.63
for i, (a, en, b, c) in enumerate(mods):
    l = 0.68 + i * 1.79
    box(s, l, y + 0.1, bw, 1.92, fill=LIGHT)
    box(s, l, y + 0.1, bw, 0.055, fill=BLUE)
    txt(s, l + 0.06, y + 0.24, bw - 0.12, 0.32, [(a, 12.5, True, BLUE)], align=PP_ALIGN.CENTER)
    txt(s, l + 0.04, y + 0.56, bw - 0.08, 0.28, [(en, 8.5, False, GRAY)], align=PP_ALIGN.CENTER)
    txt(s, l + 0.07, y + 0.86, bw - 0.14, 0.4, [(b, 9.5, False, TEXT)], align=PP_ALIGN.CENTER)
    txt(s, l + 0.05, y + 1.28, bw - 0.1, 0.62, [(c, 8.5, False, GRAY)], align=PP_ALIGN.CENTER)
    if i < 6:
        txt(s, l + bw - 0.04, y + 0.86, 0.24, 0.3, [("→", 13, True, AMBER)], align=PP_ALIGN.CENTER)
    # 我方现状徽标
    lab, col = ours[i]
    box(s, l, y + 2.08, bw, 0.34, fill=RGBColor(0xFF, 0xFF, 0xFF))
    box(s, l, y + 2.08, bw, 0.045, fill=col)
    txt(s, l, y + 2.14, bw, 0.28, [("我方：" + lab, 9.5, True, col)], align=PP_ALIGN.CENTER)
bullets(s, [
    ("论文核心主张：RAG 的效果不取决于「用不用 RAG」，而取决于「每个环节用哪种方法」——同一个模型，换个流水线配置能差出 0.13 分（0.351 → 0.483）。", 14.5, True, BLUE),
], t=y + 2.62, size=14.5, gap=8)
txt(s, 0.72, y + 3.28, 11.9, 0.34, [("论文怎么找出「最佳实践」的？三步法（我们后续实验也照这个套路做）", 14, True, BLUE)])
steps = [("① 横向比较", "每个模块各自有哪些候选方法？先各跑一遍，选出前三名", GRAY),
         ("② 单模块消融", "固定其他模块不动，一次只换一个方法，看谁贡献大", GRAY),
         ("③ 组合配方", "把每步的最优组合起来，得到「最高分」和「最高性价比」两套方案", AMBER)]
for i, (a, b, c) in enumerate(steps):
    l = 0.72 + i * 4.03
    box(s, l, y + 3.68, 3.86, 1.12, fill=LIGHT)
    box(s, l, y + 3.68, 0.055, 1.12, fill=c)
    txt(s, l + 0.16, y + 3.78, 3.6, 0.3, [(a, 13, True, c)])
    txt(s, l + 0.16, y + 4.1, 3.6, 0.62, [(b, 11, False, TEXT)])
    if i < 2:
        txt(s, l + 3.88, y + 4.05, 0.2, 0.3, [("→", 14, True, AMBER)], align=PP_ALIGN.CENTER)
note(s, "七模块流程图出自论文 Figure 1；分数区间 0.351~0.483 为其 RAG 综合得分；「我方」一行为本项目代码与实测核对结果。",
     t=6.62, c=GRAY, size=11.5)

# ============ 5 论文一实验数据 ============
s = prs.slides.add_slide(BLANK); y = head(s, "论文一的实验证据：哪些模块真的有用？", 5)
pic(s, "fig_wang.png", 0.72, y + 0.02, 8.45)
bullets(s, [
    ("① 查询分类：分数 0.428 → 0.443，同时延迟 16.4s → 11.6s（省 30%）", 13.5, True, TEXT),
    ("② 混合检索 > 纯向量：0.383 → 0.429（纯向量擅长语义，BM25 擅长专名，两者互补）", 13.5, True, TEXT),
    ("③ 重排不能省：去掉重排 0.443 → 0.430；monoT5 优于 monoBERT / RankLLaMA", 13.5, True, TEXT),
    ("④ 片段顺序有讲究：reverse（最相关的放最后、离问题最近）0.446 最优", 13.5, True, TEXT),
    ("⑤ 摘要压缩可选：Recomp 优于 LongLLMLingua（后者会改写语义、拖慢 4.5s）", 13.5, True, TEXT),
], l=9.35, t=y + 0.12, w=3.35, size=13.5, gap=11)
box(s, 0.72, 5.28, 11.9, 1.0, fill=AMBER_BG)
box(s, 0.72, 5.28, 0.06, 1.0, fill=AMBER)
txt(s, 0.95, 5.38, 11.5, 0.82,
    [("两套「配方」：追求最高分 → 查询分类 + 混合+HyDE + monoT5 + reverse + Recomp（0.483，代价是每查询 11.7s）；"
      "追求性价比 → 查询分类 + 混合 + TILDEv2 + reverse + Recomp。", 12.5, True, AMBER)], space=4)
note(s, "数据来源：Wang et al. 2024, Table 1（Commonsense / Fact-Check / ODQA / MultiHop / MedQA 五类任务平均）。",
     t=6.45, c=GRAY, size=11)

# ============ 6 论文二 UniRAG ============
s = prs.slides.add_slide(BLANK); y = head(s, "论文二：UniRAG —— 问题的「问法」本身就是检索的瓶颈", 6,
                                          "Li et al., UniRAG: Unified Query Understanding Method for RAG, ACL 2025（中国科学技术大学）")
box(s, 0.72, y, 5.85, 1.52, fill=RED_BG); box(s, 0.72, y, 0.06, 1.52, fill=DRED)
txt(s, 0.95, y + 0.1, 5.5, 0.4, [("传统做法的问题", 15, True, DRED)])
txt(s, 0.95, y + 0.5, 5.5, 0.95,
    [("① 查询增强与向量编码是两个独立模型/阶段 → 信息不共享、误差逐级累积\n"
      "② 增强策略要人工挑，而不同问题最优策略不同", 12, False, TEXT)], space=4)
box(s, 6.78, y, 5.85, 1.52, fill=GRN_BG); box(s, 6.78, y, 0.06, 1.52, fill=GREEN)
txt(s, 7.01, y + 0.1, 5.5, 0.4, [("UniRAG 的解法", 15, True, GREEN)])
txt(s, 7.01, y + 0.5, 5.5, 0.95,
    [("① 用同一个 decoder-only 大模型同时做增强与编码\n"
      "② 让模型自己选策略，并用检索器与生成器的反馈作为监督信号", 12, False, TEXT)], space=4)
txt(s, 0.72, y + 1.75, 11.9, 0.4, [("三类查询增强策略（同一个问题，不同的「检索姿势」）", 15, True, BLUE)])
cards = [("查询改写 Paraphrase", "换个更贴近文献的问法\n例：「我睡不着」→「失眠的辨证与方剂」", GRAY),
         ("查询扩展 Expansion（HyDE）", "先编一段假想答案，用答案检索\n适合「描述型」提问", GRAY),
         ("查询抽象 Abstraction（Step-Back）", "先问更上层的问题再检索\n适合「具体例子型」提问", GRAY),
         ("原样检索 Original", "问题已经很标准时不做任何加工\n省一次模型调用", GRAY)]
for i, (a, b, c) in enumerate(cards):
    card(s, 0.72 + i * 3.02, y + 2.2, 2.9, 1.18, a, b, c=c, ts=12, ds=10)
bullets(s, [("关键结论（论文 7.1 节）：不同数据集最优策略不同——PopQA 上「原查询」最好，TriviaQA/PubHealth 上「HyDE」最好。所以「固定用一种增强」本身就是错的。", 13.5, True, AMBER)],
        t=y + 3.55, size=13.5)
note(s, "通俗类比：UniRAG 相当于给「问问题」配了一个懂检索的助手，先判断该怎么问，再去问。",
     t=6.72, c=GRAY, size=12)

# ============ 7 论文二实验数据 ============
s = prs.slides.add_slide(BLANK); y = head(s, "论文二的实验证据：自适应增强到底涨了多少？", 7)
pic(s, "fig_unirag.png", 0.72, y + 0.02, 8.35)
bullets(s, [
    ("五个基准全面提升：PopQA +5.0、TriviaQA +7.4、PubHealth +6.9、ARC-C +5.1、TimeQA +4.7", 12.5, True, TEXT),
    ("消融：换回通用检索器 Contriever → 49.2 掉到 46.8，说明「懂中医的编码器」比通用检索器更关键", 12.5, False, TEXT),
    ("只喂检索反馈 47.9 / 只喂生成反馈 48.5，两个反馈都用（49.2）最好", 12.5, False, TEXT),
    ("在 2.1K 验证集上，UniRAG 选出的策略在 90% 以上情况优于原查询", 12.5, False, TEXT),
], l=9.25, t=y + 0.1, w=3.4, size=12.5, gap=9)
box(s, 0.72, 5.86, 11.9, 0.85, fill=AMBER_BG); box(s, 0.72, 5.86, 0.06, 0.85, fill=AMBER)
txt(s, 0.95, 5.96, 11.5, 0.68,
    [("另一个呼应我们的规律：论文用 5k / 10k / 20k / 50k / 100k 合成数据训练，性能随数据量持续上升 —— "
      "「数据不够，再花哨的方法也白搭」。", 12.5, True, AMBER)], space=4)
note(s, "数据来源：Li et al. 2025, Table 1（生成器 Llama-3-8B-Instruct）与 Table 2 消融、Figure 3b 数据规模、Figure 4 胜率。",
     t=6.82, c=GRAY, size=11)

# ============ 8 我方现状 ============
s = prs.slides.add_slide(BLANK); y = head(s, "回到我们自己的系统：上次实测结果回顾", 8,
                                          "同一套评测：358 题开放问答（白泽留出 300 + 原有 58） + 800 题 TCMQA 中医执业考题")
pic(s, "fig_ours.png", 0.62, y + 0.02, 12.1)
bullets(s, [
    ("好消息：加 RAG 后 ROUGE-L 从 18.18 → 23.23（+28%），术语覆盖率 0.178 → 0.223，检索命中率 99.2% —— 方向是对的。", 14, True, GREEN),
    ("坏消息：① 微调模型回答塌缩（281 字 → 43 字，52% 的回答过短）；② TCMQA 三组都在 17.5~18.0%，低于随机基线 25%；③ 术语覆盖率仍低于不检索的基座模型（0.340）。", 14, True, DRED),
], t=y + 3.42, size=14, gap=8)
note(s, "数据来源：outputs/eval_v2/results.json 与 gen_*.jsonl（bf16 推理，三组配置一致）。",
     t=6.62, c=GRAY, size=11.5)

# ============ 9 差距对照 ============
s = prs.slides.add_slide(BLANK); y = head(s, "逐条对照：论文结论 ↔ 我们的现状", 9)
table(s, [
    ["论文结论（有实验数据支撑）", "我们的现状", "造成的差距"],
    ["混合检索（向量+BM25）优于纯向量：0.383→0.429", "只有 BM25 关键词检索，没有向量检索", "术语召回仅 39.6%，问题问法一变就检不到"],
    ["重排不可省：去掉后 0.443→0.430", "没有重排，BM25 Top-5 直接进提示词", "噪声片段挤占上下文，干扰生成"],
    ["查询分类：+0.021 分且延迟 -30%", "任何问题都检索", "延迟高；简单问题也在付检索成本"],
    ["查询增强需按问题自适应选策略（5 基准全涨）", "原问题直接检索", "中医口语化提问（如「我睡不着」）召回差"],
    ["训练时混入随机文档（Dgr）→ 生成器抗噪最强", "训练语料全是「干净」的短答案", "检索噪声一来，生成器直接带偏"],
    ["片段顺序 reverse 最优（0.446）", "按 BM25 分数顺序拼接", "最相关的片段离问题最远，利用不足"],
], 0.72, y + 0.05, 11.9, 3.5, [4.9, 3.5, 3.5], fs=11.5, hfs=12.5)
box(s, 0.72, 5.32, 11.9, 1.05, fill=LIGHT); box(s, 0.72, 5.32, 0.06, 1.05, fill=BLUE)
txt(s, 0.95, 5.44, 11.5, 0.85,
    [("结论：我们只实现了七模块里的「检索」一项，且是最原始的纯关键词版本；"
      "查询分类、重排、重打包、查询增强全部缺失，生成器也没有做抗噪训练。"
      "这解释了一个反常现象——检索命中率高达 99.2%，可 RAG 增益却很小。", 13, True, BLUE)], space=4)
note(s, "左列数字均出自 Wang et al. 2024 Table 1；右列为本项目实测与代码现状核对结果。",
     t=6.72, c=GRAY, size=11)

# ============ 10 根因诊断 ============
s = prs.slides.add_slide(BLANK); y = head(s, "根因诊断：为什么命中率 99.2%，增益却这么小？", 10)
pic(s, "fig_funnel.png", 0.72, y + 0.05, 6.6)
bullets(s, [
    ("第一层「找得到段落」：99.2% —— BM25 关键词确实能定位到中医药语料。", 14, True, GREEN),
    ("第二层「找的是答案」：39.6% —— 检回来的是同类段落，不是包含答案的段落；缺向量检索与重排，专名与口语问题失灵。", 14, True, AMBER),
    ("第三层「写进答案」：22.3% —— 片段进了提示词，但生成器本身塌缩（43 字）、且没做过抗噪训练，用不满证据。", 14, True, DRED),
], l=7.6, t=y + 0.12, w=5.0, size=14, gap=12)
box(s, 0.72, 5.62, 11.9, 1.0, fill=AMBER_BG); box(s, 0.72, 5.62, 0.06, 1.0, fill=AMBER)
txt(s, 0.95, 5.73, 11.5, 0.8,
    [("这正好对应论文一的两条结论：缺「重排」→ 召回的段落排序不对；缺「Dgr 式抗噪训练」→ 生成器扛不住噪声。"
      "两篇论文指出的短板，恰好就是我们的短板。", 13, True, AMBER)], space=4)
note(s, "漏斗数据来自 outputs/eval_v2/retrieval_metrics.json 与 gen_ft_rag.jsonl。",
     t=6.76, c=GRAY, size=11)

# ============ 11 改进路线图 ============
s = prs.slides.add_slide(BLANK); y = head(s, "改进路线图：五步改动，按投入产出排序", 11)
table(s, [
    ["#", "改动", "论文依据", "预期影响", "成本"],
    ["1", "检索层加向量：bge-base-zh-v1.5 + BM25，用 RRF 融合两路结果",
     "混合检索 0.383→0.429", "术语召回 39.6% → 目标 ≥55%", "低：下载 0.4GB 模型"],
    ["2", "加 bge-reranker-v2-m3 重排：Top-10 精排到 Top-3",
     "去重排掉 0.013；monoT5 最优", "噪声下降，忠实度提升", "低：0.5GB 模型"],
    ["3", "重打包：最相关片段放在离问题最近处（reverse）",
     "reverse 0.446 最优", "长上下文利用更充分", "极低：改拼接顺序"],
    ["4", "查询侧：轻量查询改写 + 术语扩展；并加查询分类跳过简单问题",
     "查询分类 +0.021 且省 30% 延迟", "召回提升 + 延迟下降", "中：需提示词工程"],
    ["5", "生成器：train_v2（28,194 条）重训 + 训练时混入 20% 随机文档",
     "Dgr 混训抗噪最优；数据量↑性能↑", "治回答塌缩 + 抗检索噪声", "高：全量约 30 小时"],
], 0.72, y + 0.05, 11.9, 3.9, [0.5, 4.5, 2.7, 2.6, 1.6], fs=11, hfs=12)
bullets(s, [
    ("先做 1~3（只换检索侧，不动模型）：成本最低、一天内可验证，且论文明确预期收益最高。", 14, True, BLUE),
    ("再做 4（查询侧）与 5（重训）：4 需要提示词与少量标注，5 建议先用 5,000 条子集跑 1 epoch 验证塌缩是否消失，再决定全量。", 14, False, TEXT),
], t=y + 4.12, size=14, gap=8)
note(s, "「预期影响」一栏为基于论文增益幅度的目标值，非实测结果；每步完成后用同一套 358 题 + 800 题回归验证。",
     t=6.82, c=DRED, size=11.5)

# ============ 12 落地计划与验收 ============
s = prs.slides.add_slide(BLANK); y = head(s, "三周落地计划与验收标准", 12)
weeks = [("第 1 周", "修检索侧", BLUE,
           ["加向量检索 + BM25 混合（步骤 1）", "加重排 Top-10→Top-3（步骤 2）", "改片段顺序为 reverse（步骤 3）"],
           "验收：术语召回 ≥55%，ROUGE-L ≥26，忠实度上升"),
          ("第 2 周", "治生成器", AMBER,
           ["用 train_v2 前 5,000 条重训 1 epoch 验证", "训练时混入 20% 随机文档（抗噪）", "合并为 bf16 模型后重测"],
           "验收：平均回答长度 ≥150 字，安全提示率 ≥10%"),
          ("第 3 周", "补查询侧 + 全量回归", GREEN,
           ["查询改写 / 术语扩展（步骤 4）", "加入查询分类跳过简单问题", "三组配置全量回归 + 写作图表"],
           "验收：TCMQA ≥25%（超过随机基线）")]
cw = 3.86
for i, (wk, name, c, items, acc) in enumerate(weeks):
    l = 0.72 + i * 4.03
    box(s, l, y + 0.02, cw, 0.62, fill=c)
    txt(s, l, y + 0.12, cw, 0.45, [(f"{wk} · {name}", 15, True, RGBColor(0xFF, 0xFF, 0xFF))], align=PP_ALIGN.CENTER)
    box(s, l, y + 0.64, cw, 1.92, fill=LIGHT)
    bullets(s, items, l=l + 0.12, t=y + 0.78, w=cw - 0.24, size=12, gap=8)
    box(s, l, y + 2.62, cw, 0.92, fill=AMBER_BG)
    txt(s, l + 0.12, y + 2.72, cw - 0.24, 0.75, [(acc, 11.5, True, AMBER)])
table(s, [
    ["风险", "应对"],
    ["检索噪声让生成器带偏", "重排 + 训练时混入随机文档（论文 Dgr 做法）"],
    ["8GB 显存放不下大模型 / 长上下文", "已验证 bf16 合并模型仅 3.1GB；提示词控制在 2000 token 内"],
    ["评测数据泄漏导致指标虚高", "已做交叉验证：训练集与评测集重叠为 0（剔除 2 条同题）"],
], 0.72, y + 3.72, 11.9, 1.35, [4.2, 7.7], fs=11.5, hfs=12.5)

# ============ 13 结论 ============
s = prs.slides.add_slide(BLANK); y = head(s, "结论", 13)
concl = [("方法论层面", "两篇论文给的是同一件事的两面：Wang et al. 说「RAG 的收益来自每个环节的选型与组合」，UniRAG 说「查询怎么写决定了能检索到什么」。合起来就是一张完整的方法地图。", BLUE),
         ("对我们最关键的三条", "① 混合检索替代纯 BM25；② 必须加重排；③ 生成器要做抗噪训练。前两条成本低、一周内可验证，第三条需要重训但收益最大。", AMBER),
         ("我们真正的短板", "不是算法不够新，而是「数据规模 + 生成器质量」：训练集已从 194 条扩到 28,194 条，但模型还没用新数据重训；生成器塌缩是当前 RAG 增益小的直接原因。", DRED),
         ("行动优先级", "先修检索（成本最低、见效最快）→ 再重训生成器（治塌缩）→ 最后做查询增强（锦上添花）。每一步都用同一套 358 题 + 800 题回归，避免「换题对比」的自欺。", GREEN)]
yy = y + 0.1
for a, b, c in concl:
    box(s, 0.72, yy, 11.9, 1.12, fill=LIGHT); box(s, 0.72, yy, 0.06, 1.12, fill=c)
    txt(s, 0.95, yy + 0.1, 3.0, 0.4, [(a, 14.5, True, c)])
    txt(s, 4.0, yy + 0.08, 8.45, 0.95, [(b, 12.5, False, TEXT)])
    yy += 1.26
note(s, "一句话总结：RAG 不是把模型变聪明，而是把「检索什么、怎么排序、怎么组织、怎么用」这四件事做对。",
     t=6.55, c=BLUE, bg=RGBColor(0xF7, 0xF9, 0xFB), h=0.6, size=13)

# ============ 14 参考 ============
s = prs.slides.add_slide(BLANK); head(s, "参考与数据说明")
bullets(s, [
    ("[1] Wang, X. et al. Searching for Best Practices in Retrieval-Augmented Generation. EMNLP 2024, pp. 17716–17736. 复旦大学 FudanNLP。代码：github.com/FudanDNN-NLP/RAG", 13, False, TEXT),
    ("[2] Li, R. et al. UniRAG: Unified Query Understanding Method for Retrieval Augmented Generation. ACL 2025 (Long Papers), pp. 14163–14178. 中国科学技术大学。代码：github.com/smsquirrel/UniRAG", 13, False, TEXT),
    ("本项目实测数据：outputs/eval_v2/results.json、gen_{base,ft,ft_rag}.jsonl（358 题）、mcq_*.jsonl（800 题 TCMQA）、retrieval_metrics.json；数据集统计见 data/data_stats.json", 13, False, TEXT),
    ("复现脚本：scripts/build_corpus_v2.py（建语料）、prepare_rag.py（检索预计算）、run_eval_v2.py（三组评测）、make_report.py（报告与图表）", 13, False, TEXT),
], t=1.35, size=13, gap=13)
box(s, 0.72, 4.55, 11.9, 1.45, fill=AMBER_BG); box(s, 0.72, 4.55, 0.06, 1.45, fill=AMBER)
txt(s, 0.95, 4.68, 11.5, 1.25,
    [("适用范围说明（重要）", 14, True, AMBER),
     ("两篇论文的实验均基于英文与通用/西医数据集，其增益数值不能直接套用到中医场景。"
      "本报告中所有「我方」数字均为本项目实测；论文结论仅作为「改进方向的依据」，"
      "每一步改动都将用同一套评测集重新验证后再采纳。", 12.5, False, TEXT)], space=6)
txt(s, 1.0, 6.3, 11.3, 0.7, [("感谢导师指导", 24, True, BLUE)], align=PP_ALIGN.CENTER)

prs.save(OUT)
print("saved:", OUT, "slides:", len(prs.slides._sldIdLst))
