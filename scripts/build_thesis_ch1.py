"""按学院《毕业设计（样例）.doc》格式规范生成论文第1章 Word 稿。

用法：venv/Scripts/python.exe scripts/build_thesis_ch1.py
输入：docs/论文正文/第1章_前言.md
输出：docs/论文正文/第1章_前言.docx
"""
import os
import re
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = os.path.join(BASE, "docs", "论文正文", "第1章_前言.md")
OUT = os.path.join(BASE, "docs", "论文正文", "第1章_前言.docx")


def set_run_font(run, cn="宋体", en="Times New Roman", size=12, bold=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = en
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), en)
    rFonts.set(qn("w:hAnsi"), en)
    rFonts.set(qn("w:eastAsia"), cn)
    rFonts.set(qn("w:cs"), en)


def set_para_extra(p, before_lines=None, after_lines=None, first_line_chars=None):
    pPr = p._p.get_or_add_pPr()
    if before_lines is not None or after_lines is not None:
        spacing = pPr.find(qn("w:spacing"))
        if spacing is None:
            spacing = OxmlElement("w:spacing")
            pPr.append(spacing)
        if before_lines is not None:
            spacing.set(qn("w:beforeLines"), str(before_lines))
        if after_lines is not None:
            spacing.set(qn("w:afterLines"), str(after_lines))
    if first_line_chars is not None:
        ind = pPr.find(qn("w:ind"))
        if ind is None:
            ind = OxmlElement("w:ind")
            pPr.append(ind)
        ind.set(qn("w:firstLineChars"), str(first_line_chars))


def add_body(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(22)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(24)
    set_para_extra(p, first_line_chars=200)
    # 引用编号 [n] 连续串设为上标
    for seg in re.split(r"(\[\d+\](?:\[\d+\])*)", text):
        if not seg:
            continue
        r = p.add_run(seg)
        if re.fullmatch(r"(\[\d+\])+", seg):
            set_run_font(r, cn="宋体", en="Times New Roman", size=12)
            r.font.superscript = True
        else:
            set_run_font(r, cn="宋体", en="Times New Roman", size=12)


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    set_para_extra(p, before_lines=200, after_lines=200)
    r = p.add_run(text)
    set_run_font(r, cn="黑体", en="黑体", size=16, bold=False)


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(22)
    pf.space_before = Pt(14.3)
    pf.space_after = Pt(14.3)
    r = p.add_run(text)
    set_run_font(r, cn="黑体", en="黑体", size=14, bold=False)


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Pt(595.3)
    sec.page_height = Pt(841.9)
    sec.top_margin = Pt(72)
    sec.bottom_margin = Pt(72)
    sec.left_margin = Pt(90)
    sec.right_margin = Pt(90)

    lines = open(MD, encoding="utf-8").read().splitlines()
    n = 0
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("# "):
            add_h1(doc, s[2:].strip())
            n += 1
        elif s.startswith("## "):
            add_h2(doc, s[3:].strip())
            n += 1
        else:
            add_body(doc, s)
            n += 1
    doc.save(OUT)
    print("生成", OUT, "段落", n)


if __name__ == "__main__":
    main()
