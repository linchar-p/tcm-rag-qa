# -*- coding: utf-8 -*-
"""把 docs 下的 Markdown 文档转换为排版规范的 Word(.docx)。

用法：
    venv\\Scripts\\python.exe scripts\\md_to_docx.py docs/需求分析.md outputs/需求分析文档_2026-12-18.docx

支持：一级/二级/三级标题、正文段落（首行缩进）、有序/无序列表、
管道表格（含表头样式与对齐）、``` 代码块（等宽字体+浅灰底）、
行内 **加粗** 与 `代码`、--- 分隔线、页脚页码。
"""
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

CN_BODY = "宋体"
CN_HEAD = "黑体"
EN_FONT = "Times New Roman"
MONO = "Consolas"

# mermaid 代码块 → Word 插图（按出现顺序匹配；图片不存在时回退为代码块）
MERMAID_FIGS = [
    ("outputs/figs/fig_架构图.png", "图 1  系统总体架构", 17.5),
    ("outputs/figs/fig_流程图.png", "图 2  业务流程图", 17.5),
    ("outputs/figs/fig_用例图.png", "图 3  用户角色与用例图", 12.0),
]


def set_run_font(run, cn=CN_BODY, en=EN_FONT, size=None, bold=None, color=None):
    run.font.name = en
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def shade_paragraph(p, fill):
    ppr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def bottom_border(p, color="BFBFBF", sz="6"):
    ppr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    b.set(qn("w:val"), "single")
    b.set(qn("w:sz"), sz)
    b.set(qn("w:space"), "1")
    b.set(qn("w:color"), color)
    pbdr.append(b)
    ppr.append(pbdr)


def shade_cell(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcpr.append(shd)


def cell_margins(table, top=60, bottom=60, left=90, right=90):
    tblpr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for tag, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{tag}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblpr.append(mar)


def repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    h = OxmlElement("w:tblHeader")
    h.set(qn("w:val"), "true")
    trpr.append(h)


INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def add_inline(p, text, size=12, cn=CN_BODY, bold=False, color=(0, 0, 0)):
    """把含 **加粗** 与 `代码` 的文本拆成多个 run 写入段落。"""
    for part in INLINE_RE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            r = p.add_run(part[2:-2])
            set_run_font(r, cn=cn, size=size, bold=True, color=color)
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            r = p.add_run(part[1:-1])
            set_run_font(r, cn=CN_BODY, en=MONO, size=size - 1.5, bold=bold, color=(0x1F, 0x3A, 0x5F))
        else:
            r = p.add_run(part)
            set_run_font(r, cn=cn, size=size, bold=bold, color=color)


def split_table_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def is_sep_row(cells):
    return all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells) and bool(cells)


def disp_width(s):
    """估算显示宽度：中文按 2、其他按 1，去掉 Markdown 标记。"""
    s = re.sub(r"\*\*|`", "", s)
    return sum(2 if ord(ch) > 127 else 1 for ch in s)


def compute_col_widths(header, rows, total_cm=16.2):
    """按各列内容估算列宽：长文本列封顶（可按行折行），短列留 2 字符余量。"""
    ncol = max(len(header), max((len(r) for r in rows), default=0))
    raw = []
    for j in range(ncol):
        cells = [header[j]] + [r[j] if j < len(r) else "" for r in rows]
        longest = max((disp_width(c) for c in cells), default=4)
        raw.append(max(min(longest + 2, 24), 6))
    total = sum(raw)
    widths = [total_cm * w / total for w in raw]
    min_w = 1.5
    for _ in range(3):
        short = [j for j, w in enumerate(widths) if w < min_w]
        if not short:
            break
        deficit = sum(min_w - widths[j] for j in short)
        for j in short:
            widths[j] = min_w
        others = [j for j in range(ncol) if widths[j] > min_w]
        rem = sum(widths[j] for j in others) or 1.0
        for j in others:
            widths[j] -= deficit * widths[j] / rem
    return widths


def add_table(doc, header, rows, aligns):
    ncol = max(len(header), max((len(r) for r in rows), default=0))
    header = header + [""] * (ncol - len(header))
    t = doc.add_table(rows=1 + len(rows), cols=ncol)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    cell_margins(t)

    widths = compute_col_widths(header, rows)
    tblpr = t._tbl.tblPr
    tblw = tblpr.find(qn("w:tblW"))
    if tblw is None:
        tblw = OxmlElement("w:tblW")
        tblpr.append(tblw)
    tblw.set(qn("w:type"), "dxa")
    tblw.set(qn("w:w"), str(int(sum(widths) * 567)))
    for j, w in enumerate(widths):
        t.columns[j].width = Cm(w)
        for cell in t.columns[j].cells:
            cell.width = Cm(w)

    for row in t.rows:
        trpr = row._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        trpr.append(cs)
    repeat_header(t.rows[0])

    for j in range(ncol):
        c = t.rows[0].cells[j]
        shade_cell(c, "DCE6F1")
        p = c.paragraphs[0]
        p.alignment = aligns[j] if j < len(aligns) else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        if header[j]:
            add_inline(p, header[j], size=10.5, bold=True)

    for i, row in enumerate(rows):
        cells = row + [""] * (ncol - len(row))
        for j in range(ncol):
            c = t.rows[i + 1].cells[j]
            if i % 2 == 1:
                shade_cell(c, "F5F8FB")
            p = c.paragraphs[0]
            p.alignment = aligns[j] if j < len(aligns) else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            if cells[j]:
                add_inline(p, cells[j], size=10.5)

    # 表格后留一点空
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(0)
    sp.paragraph_format.line_spacing = 1.0
    for r in sp.runs:
        pass
    return t


def add_figure(doc, img_path, caption, max_w_cm=15.5, max_h_cm=17.5):
    from docx.image.image import Image as DImage
    im = DImage.from_file(img_path)
    ratio = im.px_height / im.px_width
    w_cm = max_w_cm
    if w_cm * ratio > max_h_cm:
        w_cm = max_h_cm / ratio
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(img_path, width=Cm(w_cm))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(10)
    r = cap.add_run(caption)
    set_run_font(r, cn=CN_BODY, en=EN_FONT, size=10, bold=True, color=(0x1F, 0x3A, 0x5F))


def add_code_block(doc, lines):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.3)
    pf.right_indent = Cm(0.3)
    pf.space_before = Pt(4)
    pf.space_after = Pt(8)
    pf.line_spacing = 1.0
    shade_paragraph(p, "F2F2F2")
    for idx, line in enumerate(lines):
        if idx > 0:
            p.add_run().add_break()
        r = p.add_run(line if line else " ")
        set_run_font(r, cn=CN_BODY, en=MONO, size=8.5, color=(0x33, 0x33, 0x33))
    return p


def add_page_number_footer(doc):
    sec = doc.sections[0]
    footer = sec.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("第 ")
    set_run_font(r, size=9, color=(0x80, 0x80, 0x80))
    fld1 = OxmlElement("w:fldSimple")
    fld1.set(qn("w:instr"), "PAGE")
    p._p.append(fld1)
    r2 = p.add_run(" 页 / 共 ")
    set_run_font(r2, size=9, color=(0x80, 0x80, 0x80))
    fld2 = OxmlElement("w:fldSimple")
    fld2.set(qn("w:instr"), "NUMPAGES")
    p._p.append(fld2)
    r3 = p.add_run(" 页")
    set_run_font(r3, size=9, color=(0x80, 0x80, 0x80))


def convert(md_path, out_path, figs=None):
    """figs: 可选的 mermaid→插图映射 [(路径, 图题, 最大高度cm), ...]；缺省用需求文档默认图。"""
    figs = figs if figs is not None else MERMAID_FIGS
    text = open(md_path, encoding="utf-8").read().replace("\r\n", "\n")
    lines = text.split("\n")

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.4)
    sec.top_margin = sec.bottom_margin = Cm(2.4)

    # 正文默认样式
    normal = doc.styles["Normal"]
    normal.font.name = EN_FONT
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), CN_BODY)

    add_page_number_footer(doc)

    i = 0
    n = len(lines)
    first_h1 = True
    mermaid_idx = 0
    while i < n:
        line = lines[i].rstrip()

        if not line.strip():
            i += 1
            continue

        # 代码块
        if line.strip().startswith("```"):
            lang = line.strip().strip("`").strip().lower()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip())
                i += 1
            i += 1  # 跳过结尾 ```
            if lang == "mermaid" and mermaid_idx < len(figs):
                img, cap, mh = figs[mermaid_idx]
                mermaid_idx += 1
                root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                img_abs = img if os.path.isabs(img) else os.path.join(root, img)
                if os.path.exists(img_abs):
                    add_figure(doc, img_abs, cap, max_h_cm=mh)
                    continue
            add_code_block(doc, buf)
            continue

        # 表格：当前行含 | 且下一行是分隔行
        if "|" in line and i + 1 < n and "|" in lines[i + 1] and is_sep_row(split_table_row(lines[i + 1])):
            header = split_table_row(line)
            sep = split_table_row(lines[i + 1])
            aligns = []
            for s in sep:
                if s.startswith(":") and s.endswith(":"):
                    aligns.append(WD_ALIGN_PARAGRAPH.CENTER)
                elif s.endswith(":"):
                    aligns.append(WD_ALIGN_PARAGRAPH.RIGHT)
                else:
                    aligns.append(WD_ALIGN_PARAGRAPH.LEFT)
            rows = []
            i += 2
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_table_row(lines[i]))
                i += 1
            add_table(doc, header, rows, aligns)
            continue

        # 引用块（> 开头）：去掉标记，缩进 + 小号灰蓝字
        if line.lstrip().startswith(">"):
            content = line.lstrip()[1:].strip()
            if content:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.35)
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.line_spacing = 1.35
                add_inline(p, content, size=10.5, color=(0x3A, 0x4E, 0x63))
            i += 1
            continue

        # 分隔线
        if re.fullmatch(r"-{3,}|\*{3,}", line.strip()):
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            if level == 1:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(0 if first_h1 else 12)
                p.paragraph_format.space_after = Pt(10)
                r = p.add_run(title)
                set_run_font(r, cn=CN_HEAD, en=CN_HEAD, size=22, bold=True)
                first_h1 = False
            elif level == 2:
                p = doc.add_paragraph(style="Heading 1")
                p.paragraph_format.space_before = Pt(14)
                p.paragraph_format.space_after = Pt(6)
                p.paragraph_format.keep_with_next = True
                r = p.add_run(title)
                set_run_font(r, cn=CN_HEAD, en=CN_HEAD, size=16, bold=True, color=(0x15, 0x2C, 0x4A))
                bottom_border(p)
            else:
                p = doc.add_paragraph(style="Heading 2" if level == 3 else "Heading 3")
                p.paragraph_format.space_before = Pt(10 if level == 3 else 8)
                p.paragraph_format.space_after = Pt(4)
                p.paragraph_format.keep_with_next = True
                r = p.add_run(title)
                set_run_font(r, cn=CN_HEAD, en=CN_HEAD, size=13.5 if level == 3 else 12, bold=True,
                             color=(0x1F, 0x3A, 0x5F))
            i += 1
            continue

        # 无序列表
        m = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if m:
            content = m.group(2).strip()
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.9)
            p.paragraph_format.first_line_indent = Cm(-0.45)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.4
            r = p.add_run("• ")
            set_run_font(r, size=12)
            add_inline(p, content, size=12)
            i += 1
            continue

        # 有序列表
        m = re.match(r"^(\s*)(\d+)[\.、]\s+(.*)$", line)
        if m:
            num, content = m.group(2), m.group(3).strip()
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.9)
            p.paragraph_format.first_line_indent = Cm(-0.55)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.4
            r = p.add_run(f"{num}. ")
            set_run_font(r, size=12)
            add_inline(p, content, size=12)
            i += 1
            continue

        # 普通段落（首行缩进两字符）
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(24)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.5
        add_inline(p, line.strip(), size=12)
        i += 1

    doc.save(out_path)
    return out_path


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "docs/需求分析.md"
    dst = sys.argv[2] if len(sys.argv) > 2 else "outputs/需求分析文档_2026-12-18.docx"
    figs = None
    if len(sys.argv) > 3:
        # 第三个参数：逗号分隔的 mermaid 插图路径，按顺序替换。
        captions = {
            "架构": "系统总体分层架构", "模块": "模块结构与调用关系",
            "时序": "问答处理时序", "数据库": "数据库与数据文件设计",
            "原型": "Web 界面原型", "流程图": "业务流程图",
            "部署拓扑": "单机部署拓扑与资产挂载关系",
            "部署首页": "部署完成后的系统首页（实测截图）",
            "首页标注": "系统首页与功能分区（实测截图标注）",
            "操作流程": "一次完整问答的用户操作流程",
            "历史记录页": "历史记录页组成示意（按界面控件绘制）",
        }
        paths = [p for p in sys.argv[3].split(",") if p.strip()]
        figs = []
        for idx, p in enumerate(paths, 1):
            key = os.path.splitext(os.path.basename(p))[0].replace("fig_deploy_", "").replace("fig_sd_", "").replace("fig_manual_", "").replace("fig_", "")
            cap = captions.get(key, key)
            figs.append((p.strip(), f"图 {idx}  {cap}", 17.5))
    out = convert(src, dst, figs)
    print("saved:", out)
