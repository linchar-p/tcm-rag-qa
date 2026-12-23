"""按学院《毕业设计（样例）.doc》格式规范生成论文正文 Word 稿（支持标题、正文、插图、表格、题注）。

用法：venv/Scripts/python.exe scripts/build_thesis.py <章号>
例如：venv/Scripts/python.exe scripts/build_thesis.py 3
输入：docs/论文正文/第<章号>章_*.md，图片相对路径相对该 md 所在目录
输出：同名 .docx
"""
import os
import re
import sys

from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAPTER_DIR = os.path.join(BASE, "docs", "论文正文")
AVAIL_W = Cm(14.65)  # 595.3 - 90 - 90 pt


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
    for seg in re.split(r"(\[\d+\](?:\[\d+\])*)", text):
        if not seg:
            continue
        r = p.add_run(seg)
        set_run_font(r, cn="宋体", en="Times New Roman", size=12)
        if re.fullmatch(r"(\[\d+\])+", seg):
            r.font.superscript = True


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    set_para_extra(p, before_lines=200, after_lines=200)
    r = p.add_run(text)
    set_run_font(r, cn="黑体", en="黑体", size=16)


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(22)
    pf.space_before = Pt(14.3)
    pf.space_after = Pt(14.3)
    r = p.add_run(text)
    set_run_font(r, cn="黑体", en="黑体", size=14)


def add_h3(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(22)
    pf.space_before = Pt(14.3)
    pf.space_after = Pt(14.3)
    r = p.add_run(text)
    set_run_font(r, cn="黑体", en="黑体", size=12)


def add_caption(doc, text, above=True):
    """五号黑体10.5pt居中；表题注在表上方，图题注在图下方。"""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(18)
    pf.space_before = Pt(6 if above else 2)
    pf.space_after = Pt(2 if above else 6)
    r = p.add_run(text)
    set_run_font(r, cn="黑体", en="Times New Roman", size=10.5)


def add_figure(doc, path, caption):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after = Pt(0)
    pf.keep_with_next = True  # 图与题注保持同页，避免跨页分离
    # 按可用宽度缩放，过高时按最大高度 14.0cm 收束
    from PIL import Image
    with Image.open(path) as im:
        w, h = im.size
    width_cm = 13.6
    height_cm = width_cm * h / w
    if height_cm > 14.0:
        height_cm = 14.0
        width_cm = height_cm * w / h
    p.add_run().add_picture(path, width=Cm(width_cm))
    add_caption(doc, caption, above=False)


def _cell_text_width(s):
    return sum(2 if ord(c) > 127 else 1 for c in s)


def _set_cell_borders(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcPr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        el = borders.find(qn("w:" + edge))
        if el is None:
            el = OxmlElement("w:" + edge)
            borders.append(el)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), "000000")


def add_table(doc, rows):
    """rows[0]=表头，rows[1:]=数据；宋体五号10.5pt居中，按内容分配列宽，表头跨页重复。"""
    ncols = len(rows[0])
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    # 列宽按各列最大文本宽度加权，设上下限并归一化到 14.65cm
    weights = []
    for c in range(ncols):
        mx = max(_cell_text_width(r[c]) for r in rows)
        weights.append(min(max(mx, 6), 40))
    total_w = sum(weights)
    col_cm = [14.65 * w / total_w for w in weights]
    # 编号列（首列）保证不折行，其余列至少 1.8cm
    mins = [2.3] + [1.8] * (ncols - 1)
    col_cm = [max(w, m) for w, m in zip(col_cm, mins)]
    s = sum(col_cm)
    col_cm = [w * 14.65 / s for w in col_cm]

    for ri, row in enumerate(rows):
        tr = table.rows[ri]
        # 禁止单行跨页拆分，避免 "NFR-" 与 "03" 分处两页
        trPr = tr._tr.get_or_add_trPr()
        cantSplit = OxmlElement("w:cantSplit")
        trPr.append(cantSplit)
        for ci, val in enumerate(row):
            cell = tr.cells[ci]
            cell.width = Cm(col_cm[ci])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_borders(cell)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf = p.paragraph_format
            pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            pf.line_spacing = Pt(16)
            pf.space_before = Pt(1.5)
            pf.space_after = Pt(1.5)
            r = p.add_run(val)
            set_run_font(r, cn="宋体", en="Times New Roman", size=10.5, bold=(ri == 0))
    # 表头跨页重复
    trPr = table.rows[0]._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)


def parse_table_rows(lines, i):
    rows = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            rows.append(cells)
        i += 1
    return rows, i


def build(md_path, out_path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Pt(595.3)
    sec.page_height = Pt(841.9)
    sec.top_margin = Pt(72)
    sec.bottom_margin = Pt(72)
    sec.left_margin = Pt(90)
    sec.right_margin = Pt(90)

    lines = open(md_path, encoding="utf-8").read().splitlines()
    md_dir = os.path.dirname(md_path)
    i, n = 0, 0
    pending_caption = None
    while i < len(lines):
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        if s.startswith("# "):
            add_h1(doc, s[2:].strip()); n += 1; i += 1
        elif s.startswith("## "):
            add_h2(doc, s[3:].strip()); n += 1; i += 1
        elif s.startswith("### "):
            add_h3(doc, s[4:].strip()); n += 1; i += 1
        elif s.startswith("!["):
            m = re.fullmatch(r"!\[(.+?)\]\((.+?)\)", s)
            add_figure(doc, os.path.join(md_dir, m.group(2)), m.group(1)); n += 1; i += 1
        elif re.match(r"^表\s*\d+\.\d+", s):
            pending_caption = s; n += 1; i += 1
        elif s.startswith("|"):
            rows, i = parse_table_rows(lines, i)
            if pending_caption:
                add_caption(doc, pending_caption, above=True)
                pending_caption = None
            add_table(doc, rows); n += 1
        else:
            add_body(doc, s); n += 1; i += 1
    doc.save(out_path)
    print("生成", out_path, "段落/元素", n)


def main():
    ch = sys.argv[1] if len(sys.argv) > 1 else "3"
    mds = [f for f in os.listdir(CHAPTER_DIR) if f.startswith(f"第{ch}章") and f.endswith(".md")]
    if not mds:
        raise SystemExit(f"未找到第{ch}章 md")
    md_path = os.path.join(CHAPTER_DIR, mds[0])
    out_path = md_path[:-3] + ".docx"
    build(md_path, out_path)


if __name__ == "__main__":
    main()
