# -*- coding: utf-8 -*-
"""把开题答辩演讲稿 Markdown 转成学术模板 HTML（供 doc-converter 灌入 docx）。
沿用项目既有排版规范：宋体小四首行缩进、三线表、封面 + 正文、页码。
新增：以【】开头的页面提示用独立样式（无缩进、加粗、深蓝小字），与要念的正文区分。
"""
import re, html
from pathlib import Path

import sys

MD = Path(sys.argv[1] if len(sys.argv) > 1 else r"D:/tcm-ft/outputs/开题答辩演讲稿_2026-12-10.md")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else r"C:/Users/24706/WorkBuddy/2026-11-10-15-10-46/output/b5daa5ca-9c69-4b35-b25b-9a2ee17fa9bc/stage2/formatted-开题答辩演讲稿.html")

text = MD.read_text(encoding="utf-8")


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def parse_md(md):
    lines = md.split("\n")
    blocks, i = [], 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip() or ln.strip() == "---":
            i += 1
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", ln)
        if m:
            blocks.append(("h", len(m.group(1)), m.group(2).strip()))
            i += 1
            continue
        if ln.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            if len(rows) >= 2 and re.match(r"^\|[\s\-:|]+\|$", rows[1]):
                header = [c.strip() for c in rows[0].strip("|").split("|")]
                body = [[c.strip() for c in r.strip("|").split("|")] for r in rows[2:]]
                blocks.append(("table", header, body))
            continue
        para = [ln]
        i += 1
        while i < len(lines):
            nxt = lines[i].rstrip()
            if (not nxt.strip() or nxt.strip() == "---" or re.match(r"^#{1,3}\s", nxt)
                    or nxt.lstrip().startswith("|")):
                break
            para.append(nxt)
            i += 1
        blocks.append(("p", " ".join(x.strip() for x in para)))
    return blocks


blocks = parse_md(text)

CSS = """
  @page { @bottom-center { content: counter(page); } }
  @page cover { @bottom-center { content: none; } }
  section[role="cover"] { page: cover; }
  :root {
    --fs-h1: 16pt; --fs-h2: 15pt; --fs-body: 12pt; --fs-small: 10.5pt;
    --fs-cover-title: 24pt; --ff-heading: "黑体", SimHei, sans-serif;
    --ff-body: "宋体", SimSun, serif; --lh-body: 1.6; --fw-bold: 700;
    --color-text: #000000; --color-border: #000000; --color-tip: #1E4FA8;
    --spacing-none: 0; --spacing-sm: 0.4em; --spacing-md: 0.6em;
    --spacing-block: 1em; --spacing-xl: 2em; --spacing-2xl: 3em;
    --spacing-3xl: 4em; --margin-page: 2.5cm;
  }
  * { box-sizing: border-box; margin: var(--spacing-none); padding: var(--spacing-none); }
  body { font-family: var(--ff-body); font-size: var(--fs-body); line-height: var(--lh-body);
         color: var(--color-text); background: #ffffff; padding: var(--margin-page); }
  p { font-family: var(--ff-body); font-size: var(--fs-body); text-indent: 2em;
      margin-bottom: var(--spacing-md); line-height: var(--lh-body); }
  h1, h2 { font-family: var(--ff-heading); font-weight: var(--fw-bold); color: var(--color-text); }
  h1 { font-size: var(--fs-h1); text-align: center; margin: var(--spacing-block) var(--spacing-none); }
  h2 { font-size: var(--fs-h2); margin: var(--spacing-xl) var(--spacing-none) var(--spacing-md); }
  .cover-body { text-align: center; }
  .cover-title { font-family: var(--ff-heading); font-size: var(--fs-cover-title); font-weight: var(--fw-bold);
                 text-align: center; margin-top: var(--spacing-3xl); margin-bottom: var(--spacing-xl); line-height: 1.3; }
  .cover-sub { text-align: center; font-size: var(--fs-body); margin-bottom: var(--spacing-2xl); }
  .cover-meta { text-align: center; font-size: var(--fs-body); margin-top: var(--spacing-xl); }
  .stage-tip { text-indent: var(--spacing-none); font-family: var(--ff-heading); font-weight: var(--fw-bold);
               font-size: var(--fs-small); color: var(--color-tip); margin-bottom: var(--spacing-md);
               border-left: 3px solid var(--color-tip); padding-left: var(--spacing-sm); }
  .note-box { border: 1px solid var(--color-border); padding: var(--spacing-md); margin-bottom: var(--spacing-xl); }
  .note-box p { text-indent: var(--spacing-none); font-size: var(--fs-small); margin-bottom: var(--spacing-sm); }
  .three-line-table { border-collapse: collapse; width: 100%; margin: var(--spacing-md) var(--spacing-none) var(--spacing-block); }
  .three-line-table thead tr:first-child { border-top: 2px solid var(--color-border); }
  .three-line-table thead tr:last-child { border-bottom: 1px solid var(--color-border); }
  .three-line-table tbody tr:last-child { border-bottom: 2px solid var(--color-border); }
  .three-line-table td, .three-line-table th { border-left: none; border-right: none;
      padding: var(--spacing-sm) var(--spacing-md); text-align: left; font-size: var(--fs-small); }
  .three-line-table th { font-weight: var(--fw-bold); }
  code { font-family: "Courier New", monospace; font-size: var(--fs-body); }
"""

title = ""
body_blocks = []
for b in blocks:
    if b[0] == "h" and b[1] == 1:
        title = b[2]
        continue
    body_blocks.append(b)

# 把「使用说明」整块（含说明段与时间分配表）装进带边框的说明框
parts = []
i = 0
in_notice = False
while i < len(body_blocks):
    b = body_blocks[i]
    if b[0] == "h" and b[2] == "使用说明":
        in_notice = True
        parts.append('<div class="note-box"><h2>使用说明</h2>')
        i += 1
        continue
    if in_notice and b[0] == "h" and b[2] != "使用说明":
        parts.append('</div>')
        in_notice = False
    if b[0] == "h":
        tag = "h2" if b[1] == 2 else "h3"
        parts.append(f'<{tag}>{inline(b[2])}</{tag}>')
        i += 1
        continue
    if b[0] == "table":
        header, body = b[1], b[2]
        thead = "".join(f"<th>{inline(c)}</th>" for c in header)
        tbody = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in body)
        parts.append(f'<table class="three-line-table"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>')
        i += 1
        continue
    if b[0] == "p":
        txt = b[1].strip()
        if txt.startswith("【") and "】" in txt:
            parts.append(f'<p class="stage-tip">{inline(txt)}</p>')
        else:
            parts.append(f'<p>{inline(txt)}</p>')
        i += 1
        continue
if in_notice:
    parts.append('</div>')
body_html = "\n".join(parts)

HTML = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="docx-page-size" content="A4">
<title>开题答辩演讲稿</title>
<style>{CSS}</style>
</head>
<body>
<section role="cover">
  <div class="cover-body">
    <p class="cover-title">开题答辩演讲稿</p>
    <p class="cover-sub">基于 RAG 的中医药知识智能问答系统设计与实现</p>
  </div>
  <p class="cover-meta">汇报人：黄丹　·　软件学院 23 数据科学与大数据技术 2 班<br>指导教师：吴宗波　·　2026 年 12 月</p>
</section>
<section role="body" data-page-restart="1">
{body_html}
</section>
</body>
</html>
"""

OUT.write_text(HTML, encoding="utf-8")
print("saved:", OUT)
print("chars:", len(HTML))
