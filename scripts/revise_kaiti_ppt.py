# -*- coding: utf-8 -*-
"""开题答辩PPT四处修改（保留run格式）：
1) 第2页：删"学生电脑难以承载"硬件困难句 + 规格框补全为真实规格
2) 第3页：研究现状表三行换成19篇参考文献表内的真实工作
3) 第8页：拆开"α=0.5 + 0.4561"口径混用
4) 第9页：验证边界行补入 2×2 矩阵核心结论
"""
from pptx import Presentation
from pptx.util import Pt, Inches
from pptx.dml.color import RGBColor
import os

SRC = r'C:/Users/24706/Desktop/开题答辩PPT.pptx'
OUT = 'outputs/开题答辩PPT_改进版_2026-12-09.pptx'
prs = Presentation(SRC)


def set_para(para, pieces):
    """pieces: list of (text, rgb_or_None, bold_or_None, size_or_None); 保留首个run的字体名"""
    runs = para.runs
    assert runs, '段落无run'
    base_font = runs[0].font.name
    # 复用足够多的run，多余的清空
    for i, (text, rgb, bold, size) in enumerate(pieces):
        r = runs[i] if i < len(runs) else para.add_run()
        r.text = text
        r.font.name = base_font
        if size is not None:
            r.font.size = Pt(size)
        if rgb is not None:
            r.font.color.rgb = RGBColor.from_string(rgb)
        if bold is not None:
            r.font.bold = bold
    for j in range(len(pieces), len(runs)):
        runs[j].text = ''


INK = '1A2230'
BLUE = '1E4FA8'

# ---------- 1) 第2页：删硬件困难句 + 规格框改为真实规格 ----------
s2 = prs.slides[1]
for sh in s2.shapes:
    if not sh.has_text_frame:
        continue
    t = sh.text_frame.text
    if '学生电脑难以承载' in t:
        for pi, para in enumerate(sh.text_frame.paragraphs):
            if '学生电脑难以承载' in para.text:
                # 该段为 "· " + 正文两个run → 整段清空（删除这一条）
                for r in para.runs:
                    r.text = ''
    if 'Qwen2.5-1.5B-Instruct 4bit' in t and '1GB' in t:
        para = sh.text_frame.paragraphs[0]
        set_para(para, [
            ('基座 ', INK, None, 12),
            ('Qwen2.5-1.5B-Instruct', BLUE, True, 12),
            ('：约 15 亿参数 / 28 层 / 隐藏维 1536；4bit 量化后约 1GB，RTX 4060 8GB 可完成训练与推理。', INK, None, 12),
        ])

# ---------- 2) 第3页：研究现状表换成19篇表内文献 ----------
s3 = prs.slides[2]
for sh in s3.shapes:
    if not sh.has_table:
        continue
    tb = sh.table
    # 行1: 知识图谱驱动 -> 张雪芹等、赖鸿皓等（均在[1]-[19]）
    set_para(tb.cell(1, 0).text_frame.paragraphs[0], [('知识组织与图谱', INK, True, 12)])
    set_para(tb.cell(1, 1).text_frame.paragraphs[0], [('张雪芹等、赖鸿皓等', INK, None, 12)])
    set_para(tb.cell(1, 2).text_frame.paragraphs[0], [('知识图谱与大模型结合，提升中医证据的结构化表示与可追溯性', INK, None, 12)])
    set_para(tb.cell(1, 3).text_frame.paragraphs[0], [('图谱工程量大，超出本科毕设资源范围', INK, None, 12)])
    # 行2: 领域适配RAG -> Zhong DFGLM-TCM、Yan ShenNongDiet（[16][17]）
    set_para(tb.cell(2, 0).text_frame.paragraphs[0], [('领域适配 RAG', INK, True, 12)])
    set_para(tb.cell(2, 1).text_frame.paragraphs[0], [('DFGLM-TCM、ShenNongDiet', INK, None, 12)])
    set_para(tb.cell(2, 2).text_frame.paragraphs[0], [('知识驱动与证据约束生成，使答案对应明确依据', INK, None, 12)])
    set_para(tb.cell(2, 3).text_frame.paragraphs[0], [('面向诊疗或推荐任务，未做小模型四组分离评估', INK, None, 12)])
    # 行3: 小模型轻量微调 -> Dettmers QLoRA、Chen RGB、Zhu RAGEval（[14][18][19]）
    set_para(tb.cell(3, 0).text_frame.paragraphs[0], [('轻量微调与评测', INK, True, 12)])
    set_para(tb.cell(3, 1).text_frame.paragraphs[0], [('QLoRA、RGB、RAGEval', INK, None, 12)])
    set_para(tb.cell(3, 2).text_frame.paragraphs[0], [('量化低秩微调降低门槛，多维指标支持效果评测', INK, None, 12)])
    set_para(tb.cell(3, 3).text_frame.paragraphs[0], [('缺少统一条件下微调与 RAG 边际贡献比较', INK, None, 12)])

# ---------- 3) 第8页：拆开口径混用 ----------
s8 = prs.slides[7]
for sh in s8.shapes:
    if not sh.has_text_frame:
        continue
    t = sh.text_frame.text
    if 'α = 0.5' in t and '0.4561' in t:
        for pi, para in enumerate(sh.text_frame.paragraphs):
            if 'α = 0.5' in para.text:
                set_para(para, [
                    ('· ', INK, None, 13.5),
                    ('当前链路术语召回 ', INK, None, 13.5),
                    ('0.4561', BLUE, True, 13.5),
                    ('；权重扫描中 α = 0.5 的术语召回为 ', INK, None, 13.5),
                    ('0.4302', BLUE, True, 13.5),
                    ('，二者口径不同。', INK, None, 13.5),
                ])

# ---------- 4) 第9页：验证边界行补 2×2 核心结论 ----------
import copy
s9 = prs.slides[8]
old_note = None
for sh in s9.shapes:
    if not sh.has_text_frame:
        continue
    t = sh.text_frame.text
    if '验证边界' in t and 'R3-fast' in t:
        set_para(sh.text_frame.paragraphs[0], [
            ('2×2 对照：', BLUE, True, 12.75),
            ('微调提升覆盖率 +0.0618 / +0.0583，RAG 降低幻觉密度 −1.47 / −2.14 个/千字。', INK, None, 12.75),
        ])
        sh.top = Inches(5.80)
    if t.strip().startswith('注：') and '量纲' in t:
        old_note = sh
# 验证边界下移到第二行，保留图注作为第三行；复制一个文本框承托图注
if old_note is not None:
    set_para(old_note.text_frame.paragraphs[0], [
        ('验证边界：', BLUE, True, 12.75),
        ('R3-fast 15.6 分钟等效、提速 10 倍；358 题配对检验无统计显著收益。', INK, None, 12.75),
    ])
    old_note.top = Inches(6.14)
    # 复制原图注框，恢复量纲说明，放在第三行
    new_el = copy.deepcopy(old_note._element)
    old_note._element.addnext(new_el)
    from pptx.shapes.autoshape import Shape as _Shape
    note3 = _Shape(new_el, s9.shapes)
    note3.top = Inches(6.48)
    set_para(note3.text_frame.paragraphs[0], [
        ('注：', INK, True, 12.0),
        ('ROUGE-L÷100、答案长度÷1000、幻觉密度÷20、引用率×100 仅为同图量纲处理；配对检验 p > 0.05。', INK, None, 12.0),
    ])

os.makedirs('outputs', exist_ok=True)
prs.save(OUT)
print('已生成', OUT, os.path.getsize(OUT), 'bytes')
