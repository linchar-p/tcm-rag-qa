# -*- coding: utf-8 -*-
"""生成《基于 RAG 的中医药知识智能问答系统》本周汇报 PPT（13 页，学术风格）。"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn

BLUE   = RGBColor(0x1F, 0x3A, 0x5F)
GRAY   = RGBColor(0x5B, 0x7C, 0x99)
AMBER  = RGBColor(0xC0, 0x8A, 0x2E)
DRED   = RGBColor(0xA2, 0x3B, 0x3B)
ZEBRA  = RGBColor(0xF2, 0xF5, 0xF8)
LIGHT  = RGBColor(0xEA, 0xEF, 0xF5)
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
TEXT   = RGBColor(0x2B, 0x2B, 0x2B)
FONT   = "微软雅黑"

prs = Presentation()
prs.slide_width  = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = 13.333, 7.5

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

def box(slide, l, t, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(l), Inches(t), Inches(w), Inches(h))
    s.fill.solid() if fill else s.fill.background()
    if fill: s.fill.fore_color.rgb = fill
    if line: s.line.color.rgb = line; s.line.width = Pt(0.75)
    else: s.line.fill.background()
    s.shadow.inherit = False
    return s

def txt(slide, l, t, w, h, lines, size=16, color=TEXT, bold=False,
        align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=6):
    """lines: list of (text,size,bold,color) 或 纯字符串"""
    tb = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(space)
        if isinstance(ln, str):
            r = p.add_run(); r.text = ln; sr(r, size, bold, color)
        else:
            t_, s_, b_, c_ = ln
            r = p.add_run(); r.text = t_; sr(r, s_, b_, c_)
    return tb

def title(slide, text, num=None):
    txt(slide, 0.6, 0.32, 11.5, 0.7, [(text, 28, True, BLUE)])
    ln = box(slide, 0.62, 1.06, 12.1, 0.028, fill=BLUE)
    if num:
        txt(slide, 12.35, 6.95, 0.7, 0.4, [(str(num), 12, False, GRAY)],
            align=PP_ALIGN.RIGHT)

def bullets(slide, items, l=0.7, t=1.4, w=12.0, size=17, gap=10):
    lines = []
    for it in items:
        if isinstance(it, tuple):
            lines.append(it)
        else:
            lines.append(("• " + it, size, False, TEXT))
    txt(slide, l, t, w, 0.4 * len(items) + 0.3, lines, space=gap)

def table(slide, data, l, t, w, h, widths, fs=13, hfs=13):
    rows, cols = len(data), len(data[0])
    gt = slide.shapes.add_table(rows, cols, Inches(l), Inches(t), Inches(w), Inches(h))
    tbl = gt.table
    tbl.first_row = True; tbl.horz_banding = False
    for j, cw in enumerate(widths):
        tbl.columns[j].width = Inches(cw)
    for i in range(rows):
        tbl.rows[i].height = Inches(h / rows)
        for j in range(cols):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.06)
            c.margin_top = c.margin_bottom = Inches(0.03)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            c.fill.fore_color.rgb = BLUE if i == 0 else (ZEBRA if i % 2 == 0 else WHITE)
            tf = c.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]; p.alignment = PP_ALIGN.LEFT
            r = p.add_run(); r.text = str(data[i][j])
            sr(r, hfs if i == 0 else fs, i == 0, WHITE if i == 0 else TEXT)
    return tbl

def card(slide, l, t, w, h, head, body, hc=BLUE):
    box(slide, l, t, w, h, fill=LIGHT)
    box(slide, l, t, w, 0.06, fill=hc)
    txt(slide, l + 0.15, t + 0.18, w - 0.3, 0.5, [(head, 17, True, hc)])
    txt(slide, l + 0.15, t + 0.75, w - 0.3, h - 0.9,
        [(b, 13, False, TEXT) for b in body], space=6)

# ============ 1 封面 ============
s = prs.slides.add_slide(BLANK)
box(s, 0, 0, W, 0.12, fill=BLUE)
txt(s, 1.0, 2.15, 11.3, 1.4, [("基于 RAG 的中医药知识智能问答系统", 40, True, BLUE)],
    align=PP_ALIGN.CENTER)
txt(s, 1.0, 3.55, 11.3, 0.8, [("本周进展汇报 —— 实验评估方案设计与语料建设", 20, False, GRAY)],
    align=PP_ALIGN.CENTER)
box(s, 5.17, 4.55, 3.0, 0.02, fill=GRAY)
txt(s, 1.0, 4.9, 11.3, 0.9,
    [("汇报人：〔姓名〕      导师：〔导师〕", 16, False, TEXT),
     ("日期：2026-10-28", 16, False, TEXT)], align=PP_ALIGN.CENTER, space=8)
txt(s, 1.0, 6.6, 11.3, 0.5, [("毕业设计中期汇报", 13, False, GRAY)], align=PP_ALIGN.CENTER)

# ============ 2 任务与结论 ============
s = prs.slides.add_slide(BLANK); title(s, "本周任务与结论速览", 2)
txt(s, 0.7, 1.3, 12, 0.4, [("导师本周要求", 18, True, BLUE)])
bullets(s, ["分析论文的实验评估选择，说明后续实验的评估标准及选择理由",
            "为论文寻找训练语料并进行清洗"], t=1.8, size=16)
box(s, 0.7, 3.15, 11.95, 3.5, fill=LIGHT)
box(s, 0.7, 3.15, 11.95, 0.06, fill=BLUE)
txt(s, 0.95, 3.4, 11.4, 0.45, [("本周结论（先行）", 19, True, BLUE)])
bullets(s, [
    ("① 评估遵循「分层评估」：检索层 + 生成层，双轨指标 + 人工抽检", 17, True, TEXT),
    ("② 语料已盘点并补齐：现有扫描书需 OCR，另补充 6 类开源结构化语料", 17, True, TEXT),
    ("③ 下周进入清洗 + 搭 baseline + 跑对比实验", 17, True, TEXT),
], l=0.95, t=4.05, w=11.4, size=17, gap=16)

# ============ 3 分层评估 ============
s = prs.slides.add_slide(BLANK); title(s, "为什么 RAG 必须分层评估", 3)
bullets(s, [
    "RAG = 检索器 + 生成器，任一环节出错都会导致端到端答错",
    "只看端到端准确率：无法定位错在「没检索到」还是「检索到但答错」",
    "副产品：可量化每个模块的贡献，为消融实验提供依据",
], t=1.35, size=16)
card(s, 0.8, 3.35, 5.75, 2.9, "检索层",
     ["核心问题：该找的证据找到了吗？", "", "→ 衡量 Recall / 排序质量", "指标：Recall@k、MRR、NDCG@k"])
card(s, 6.85, 3.35, 5.75, 2.9, "生成层",
     ["核心问题：找到了有没有用对、有没有编造？", "", "→ 衡量忠实度 / 相关性", "指标：Faithfulness、Answer Relevance"], hc=GRAY)

# ============ 4 检索层指标 ============
s = prs.slides.add_slide(BLANK); title(s, "检索层指标与选择理由", 4)
table(s, [
    ["指标", "含义", "为什么选"],
    ["Recall@k", "正确答案所在片段是否进入前 k", "RAG 前提是「证据在上下文里」，直接衡量这一前提"],
    ["MRR", "正确片段排名的倒数均值", "只有一个正确片段时，衡量排序好坏"],
    ["NDCG@k", "多相关片段的位置折扣", "一个症状常对应多条条文，需考虑多相关"],
    ["Hit Rate", "粗粒度命中率", "快速看整体可用性"],
], 0.7, 1.5, 11.95, 3.6, [2.0, 4.4, 5.55], fs=14, hfs=15)
txt(s, 0.7, 5.5, 11.95, 0.9,
    [("不主用 Precision：中医文档大量「相关但不精确」的段落会压低 Precision，误导判断。", 15, False, DRED)])

# ============ 5 生成层指标 ============
s = prs.slides.add_slide(BLANK); title(s, "生成层指标与选择理由", 5)
table(s, [
    ["指标", "含义", "为什么选"],
    ["Faithfulness 忠实度", "答案论断能否在检索上下文中找到依据", "医疗场景第一原则：防幻觉、防张冠李戴"],
    ["Answer Relevance 相关性", "答案是否切题", "防止答非所问"],
    ["Context Precision / Recall", "检索到的上下文本身质量", "连接检索层与生成层"],
    ["事实正确性（人工/医师）", "方剂、剂量、证候是否正确", "医疗安全底线，一票否决"],
], 0.7, 1.4, 11.95, 3.3, [3.1, 4.35, 4.5], fs=13, hfs=14)
box(s, 0.7, 5.0, 11.95, 1.6, fill=RGBColor(0xFB, 0xF3, 0xE2))
box(s, 0.7, 5.0, 0.08, 1.6, fill=AMBER)
txt(s, 0.95, 5.15, 11.5, 1.35,
    [("为什么不用 BLEU / ROUGE 作主指标（只作辅助、不作主判据）", 16, True, AMBER),
     ("开放域中医问答存在大量等价表述（「太阳病」≈「表证初起」），n-gram 重叠无法反映语义正确。", 14, False, TEXT)], space=8)

# ============ 6 评测数据集 ============
s = prs.slides.add_slide(BLANK); title(s, "评测数据集的选择与理由", 6)
table(s, [
    ["数据集", "规模", "作用", "为什么选"],
    ["TCMBench / TCMEval", "6,482 题（1,300 带标准解析）", "知识对错", "源自执业医师考试，有金标准"],
    ["TCMQA", "33,872 题 + 5,250 条医师标注", "对照人类水平", "提供医师基线（64.9%），可答「是否达到医师水平」"],
    ["自建测试集", "100~200 条（人工写答案+标证据段）", "测检索链路", "公开集多为选择题，测不了 Recall@k"],
], 0.7, 1.5, 11.95, 3.2, [2.4, 3.6, 1.7, 4.25], fs=13, hfs=14)
txt(s, 0.7, 5.1, 11.95, 0.9,
    [("二者互补：公开基准测「知识对不对」，自建集测「检索 + 生成」整条链路。", 16, False, BLUE)])

# ============ 7 流程与严谨性 ============
s = prs.slides.add_slide(BLANK); title(s, "评估流程与统计严谨性", 7)
box(s, 0.7, 1.4, 11.95, 1.15, fill=LIGHT)
txt(s, 0.9, 1.55, 11.55, 0.9,
    [("构建测试集 → 跑检索 → 算 Recall/MRR/NDCG → 跑生成 → 算忠实度/相关性", 14, True, BLUE),
     ("→ LLM 判分 + 专家抽检 → 汇总 + 显著性", 14, True, BLUE)], space=6)
txt(s, 0.7, 2.95, 12, 0.4, [("严谨性设计", 18, True, BLUE)])
bullets(s, [
    "每个配置重复 3 次，报均值 ± 标准差（LLM 有随机性）",
    "配对 t 检验 / Bootstrap 置信区间，报告显著性",
    "LLM-as-Judge 全量自动评 + 中医专业人工抽检 50~100 条，计算一致性（Cohen's κ）",
    "消融实验对应参数对比：嵌入 / 分块 / 检索策略 / 重排 / 生成器",
], t=3.5, size=16, gap=14)

# ============ 8 语料现状 ============
s = prs.slides.add_slide(BLANK); title(s, "语料现状盘点：现有 vs 缺口", 8)
card(s, 0.7, 1.5, 5.85, 4.7, "现有（D:\\中医药资料）",
     ["扫描版 PDF 图书（数十本，林政宏系列、针灸、脉学等）",
      "老式 .doc 文档、超星 .pdg 图书",
      "少量纯文本（如《零起点学中医》.txt）",
      "", "→ 是「书架」，不是「数据库」"])
card(s, 6.85, 1.5, 5.8, 4.7, "缺口",
     ["扫描件无法直接检索 → 需 OCR",
      "无结构化问答对",
      "无公开评测集",
      "格式混杂（PDF / DOC / PDG）",
      "", "→ RAG 需要干净、可切分、可溯源的文本"], hc=DRED)

# ============ 9 开源语料 ============
s = prs.slides.add_slide(BLANK); title(s, "已补充的开源语料（按用途）", 9)
table(s, [
    ["语料", "规模（实测）", "用途", "许可"],
    ["ShizhenGPT 典籍语料 Book Corpus", "1.9GB，3256 部教材文本", "RAG 知识库（核心）", "Apache-2.0"],
    ["zhongyi-books", "21 部经典，8.5MB", "经典条文补充", "学习研究"],
    ["白泽中医药语料 V3", "157,437 条 QA（约110MB）", "微调 / QA 增强", "Apache-2.0"],
    ["TCM-Instruction（ShizhenGPT）", "约2.7万条指令，283MB", "微调", "Apache-2.0"],
    ["TCMQA", "33,872 题 + 5,250 条医师标注", "评测", "引用"],
    ["TCMBench", "6,482 题（三层，带解析）", "评测", "引用"],
    ["cMedQA2（备选）", "10 万级通用医疗 QA", "跨域对比", "研究"],
], 0.7, 1.4, 11.95, 5.1, [3.7, 3.5, 2.6, 2.15], fs=13, hfs=14)

# ============ 10 用途映射 ============
s = prs.slides.add_slide(BLANK); title(s, "语料用途映射（三分法）", 10)
card(s, 0.7, 1.5, 3.85, 3.5, "知识库（检索文档）",
     ["TCM_Book_Corpus", "zhongyi-books", "现有扫描书 OCR 后", "", "→ 长文本，供检索"])
card(s, 4.75, 1.5, 3.85, 3.5, "微调数据",
     ["白泽 V3", "TCM-Instruction", "", "（可选，与已有 LoRA 结合）", "→ 指令 / QA 对"], hc=GRAY)
card(s, 8.8, 1.5, 3.85, 3.5, "评测数据",
     ["TCMQA", "TCMBench", "自建测试集", "", "→ 只评测，不训练"], hc=AMBER)
box(s, 0.7, 5.35, 11.95, 1.15, fill=RGBColor(0xF7, 0xE9, 0xE9))
box(s, 0.7, 5.35, 0.08, 1.15, fill=DRED)
txt(s, 0.95, 5.5, 11.5, 0.9,
    [("原则：同一份数据不在「训练」和「评测」中重复出现，避免数据泄漏", 16, True, DRED),
     ("评测集严禁进入训练或向量索引——一旦进了索引，指标就虚高了", 14, False, TEXT)], space=6)

# ============ 11 清洗方案 ============
s = prs.slides.add_slide(BLANK); title(s, "数据清洗方案", 11)
steps = ["格式统一", "去噪", "去重", "质量过滤", "脱敏", "元数据标注"]
for i, st in enumerate(steps):
    l = 0.7 + i * 2.0
    box(s, l, 1.45, 1.75, 0.62, fill=BLUE if i % 2 == 0 else GRAY)
    txt(s, l, 1.52, 1.75, 0.5, [(st, 14, True, WHITE)], align=PP_ALIGN.CENTER)
bullets(s, [
    "扫描书：PaddleOCR / MinerU 识别 → 人工抽检纠错 → 按篇章切分",
    "典籍文本：按「卷/篇/条」结构化，保留标题层级",
    "QA 对：统一字段，过滤低质，去重",
], t=2.45, size=16, gap=12)
box(s, 0.7, 4.35, 11.95, 2.15, fill=RGBColor(0xFB, 0xF3, 0xE2))
box(s, 0.7, 4.35, 0.08, 2.15, fill=AMBER)
txt(s, 0.95, 4.5, 11.5, 1.9,
    [("实测踩到的两个坑", 16, True, AMBER),
     ("① 白泽 V3 原始 JSON 尾部被发布方截断（缺 ]），json.load 会失败 → 需容错解析，已确认可恢复 157,437 条", 14, False, TEXT),
     ("② 部分典籍存在 Latin-1 / UTF-8 混编乱码（如《伤寒论》）→ 需编码检测与修复", 14, False, TEXT)], space=8)

# ============ 12 下周计划 ============
s = prs.slides.add_slide(BLANK); title(s, "下周计划", 12)
items = [
    ("完成 TCM_Book_Corpus 等语料下载与格式核查（本周已完成）", GRAY),
    ("搭建清洗流水线，产出第一版知识库（JSONL + metadata）", TEXT),
    ("建立向量索引（FAISS），跑通 baseline 问答", TEXT),
    ("启动 E1~E5 对比实验（嵌入 / 分块 / 检索策略 / 重排 / 生成器）", TEXT),
    ("产出检索与生成指标初值", TEXT),
]
y = 1.55
for i, (t_, c_) in enumerate(items, 1):
    box(s, 0.75, y, 0.5, 0.5, fill=BLUE if c_ == TEXT else GRAY, shape=MSO_SHAPE.OVAL)
    txt(s, 0.75, y + 0.03, 0.5, 0.45, [(str(i), 15, True, WHITE)], align=PP_ALIGN.CENTER)
    txt(s, 1.45, y + 0.02, 11.0, 0.55, [(t_, 17, c_ == GRAY, c_)])
    y += 1.0

# ============ 13 参考与致谢 ============
s = prs.slides.add_slide(BLANK); title(s, "参考来源与致谢")
bullets(s, [
    "ShizhenGPT：arXiv:2508.14706；数据集 FreedomIntelligence/TCM-Pretrain-Data-ShizhenGPT",
    "白泽中医药语料 V3：DigitalIntelligenceCenter-of-ICMM（HuggingFace）",
    "zhongyi-books：wobure/zhongyi-books（HuggingFace）",
    "TCMQA：arXiv:2609.33014；TechTCM/TCMQA",
    "TCMBench：github.com/ywjawmw/TCMBench",
], t=1.6, size=15, gap=14)
txt(s, 1.0, 5.6, 11.3, 0.9, [("感谢导师指导", 26, True, BLUE)], align=PP_ALIGN.CENTER)

OUT = r"D:/tcm-ft/outputs/中医药RAG_本周汇报_2026-10-28.pptx"
prs.save(OUT)
print("saved:", OUT, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))
