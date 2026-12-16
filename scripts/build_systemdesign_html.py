# -*- coding: utf-8 -*-
"""把系统设计章节 Markdown 转成学术模板 HTML（供 doc-converter 灌入 docx）。
遵循 doc-typeset academic-paper 规范：宋体小四首行缩进、三线表、h1~h3 标题语义、
封面 section(role=cover) + 正文 section(role=body, data-page-restart=1) + @page 页码。
"""
import re, html, json
from pathlib import Path

RID = "b5daa5ca-9c69-4b35-b25b-9a2ee17fa9bc"
WS = Path(r"C:\Users\24706\WorkBuddy\2026-11-10-15-10-46")
MD = WS / "output" / RID / "stage1" / "final_draft.md"
OUT = WS / "output" / RID / "stage2" / "formatted-系统设计.html"

text = MD.read_text(encoding="utf-8")


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def parse_md(md):
    lines = md.split("\n")
    blocks = []
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip():
            i += 1
            continue
        # 标题
        m = re.match(r"^(#{1,3})\s+(.*)$", ln)
        if m:
            blocks.append(("h", len(m.group(1)), m.group(2).strip()))
            i += 1
            continue
        # 表格
        if ln.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            if len(rows) >= 2 and re.match(r"^\|[\s\-:|]+\|$", rows[1]):
                header = [c.strip() for c in rows[0].strip("|").split("|")]
                body = []
                for r in rows[2:]:
                    body.append([c.strip() for c in r.strip("|").split("|")])
                blocks.append(("table", header, body))
            continue
        # 普通段落（合并连续非空非特殊行）
        para = [ln]
        i += 1
        while i < len(lines):
            nxt = lines[i].rstrip()
            if (not nxt.strip() or re.match(r"^#{1,3}\s", nxt)
                    or nxt.lstrip().startswith("|")):
                break
            para.append(nxt)
            i += 1
        blocks.append(("p", " ".join(x.strip() for x in para)))
    return blocks


blocks = parse_md(text)

# H1 作为文档标题，跳过（封面单独处理）；定位各 H2 章节
title = ""
body_blocks = []
for b in blocks:
    if b[0] == "h" and b[1] == 1:
        title = b[2]
        continue
    body_blocks.append(b)

CSS = """
  @page { @bottom-center { content: counter(page); } }
  @page cover { @bottom-center { content: none; } }
  section[role="cover"] { page: cover; }
  :root {
    --fs-h1: 16pt; --fs-h2: 15pt; --fs-h3: 12pt; --fs-body: 12pt; --fs-small: 10.5pt;
    --fs-cover-title: 22pt; --ff-heading: "黑体", SimHei, sans-serif;
    --ff-body: "宋体", SimSun, serif; --ff-code: "Courier New", monospace;
    --lh-body: 1.5; --fw-bold: 700;
    --color-text: #000000; --color-muted: #555555; --color-border: #000000; --color-bg: #ffffff;
    --spacing-block: 1em; --spacing-paragraph: 0.6em; --spacing-none: 0;
    --spacing-sm: 0.4em; --spacing-md: 0.6em; --spacing-lg: 1em; --spacing-xl: 2em;
    --spacing-2xl: 3em; --spacing-3xl: 4em; --margin-page: 2.5cm;
  }
  * { box-sizing: border-box; margin: var(--spacing-none); padding: var(--spacing-none); }
  body { font-family: var(--ff-body); font-size: var(--fs-body); line-height: var(--lh-body);
         color: var(--color-text); background: var(--color-bg); padding: var(--margin-page); }
  p { font-family: var(--ff-body); font-size: var(--fs-body); text-indent: 2em;
      margin-bottom: var(--spacing-paragraph); line-height: var(--lh-body); }
  h1, h2, h3 { font-family: var(--ff-heading); font-weight: var(--fw-bold); color: var(--color-text); }
  h1 { font-size: var(--fs-h1); text-align: center; margin: var(--spacing-block) var(--spacing-none); }
  h2 { font-size: var(--fs-h2); margin: var(--spacing-xl) var(--spacing-none) var(--spacing-md); }
  h3 { font-size: var(--fs-h3); margin: var(--spacing-block) var(--spacing-none) var(--spacing-sm); }
  .cover-body { text-align: center; }
  .cover-title { font-family: var(--ff-heading); font-size: var(--fs-cover-title); font-weight: var(--fw-bold);
                 text-align: center; margin-top: var(--spacing-3xl); margin-bottom: var(--spacing-xl); line-height: var(--lh-body); }
  .cover-sub { text-align: center; font-size: var(--fs-body); margin-bottom: var(--spacing-2xl); }
  .cover-meta { text-align: center; font-size: var(--fs-body); margin-top: var(--spacing-xl); }
  .abstract { margin-bottom: var(--spacing-xl); padding: var(--spacing-block); border-left: 3px solid var(--color-text); }
  .abstract-heading { font-weight: var(--fw-bold); text-indent: var(--spacing-none); }
  .abstract-text { text-indent: var(--spacing-none); }
  .keywords { margin-top: var(--spacing-sm); text-indent: var(--spacing-none); }
  .three-line-table { border-collapse: collapse; width: 100%; margin: var(--spacing-md) var(--spacing-none) var(--spacing-block); }
  .three-line-table caption { font-size: var(--fs-small); text-align: center; margin-bottom: var(--spacing-sm); }
  .three-line-table thead tr:first-child { border-top: 2px solid var(--color-border); }
  .three-line-table thead tr:last-child { border-bottom: 1px solid var(--color-border); }
  .three-line-table tbody tr:last-child { border-bottom: 2px solid var(--color-border); }
  .three-line-table td, .three-line-table th { border-left: none; border-right: none;
      padding: var(--spacing-sm) var(--spacing-md); text-align: left; font-size: var(--fs-small); }
  .three-line-table th { font-weight: var(--fw-bold); }
  .references { margin-top: var(--spacing-xl); }
  .ref-item { text-indent: var(--spacing-none); font-size: var(--fs-small); margin-bottom: var(--spacing-sm); }
  code { font-family: var(--ff-code); font-size: var(--fs-body); }
"""

parts = []
in_refs = False
last_was_h2 = False
LEAD = {
    "三、数据层设计": "数据层负责将多源中医药资料转化为可供检索与生成统一调用的知识表示，包括知识库构建、语料版本选型与指令数据集三部分。",
    "四、检索层设计": "检索层承担从用户问题到证据片段的转换，其设计直接影响生成答案的事实依据质量。",
    "五、生成层设计": "生成层在检索提供的证据约束下组织自然语言答案，涉及基座选型、微调方案与提示解码设置。",
    "六、评测层设计": "评测层独立于在线问答链路，用于在统一测试集上量化各模块的边际贡献并验证设计取舍。",
}
for b in body_blocks:
    if b[0] == "h" and b[2].strip() == "参考文献":
        in_refs = True
        parts.append('<div class="references"><h2>参考文献</h2>')
        continue
    if b[0] == "h":
        lvl, txt = b[1], b[2]
        tag = "h2" if lvl == 2 else "h3"
        if tag == "h3" and last_was_h2:
            # h2 后直接 h3：补一句章节导语（按章节取预置文本）
            prev_h2 = next((x[2] for x in reversed(parts) if "<h2>" in x), "")
            m = re.search(r"<h2>(.*?)</h2>", prev_h2)
            key = re.sub(r"<[^>]+>", "", m.group(1)) if m else ""
            lead = LEAD.get(key, "本节介绍相关设计内容。")
            parts.append(f'<p class="abstract-text">{inline(lead)}</p>')
        parts.append(f'<{tag}>{inline(txt)}</{tag}>')
        last_was_h2 = (tag == "h2")
        continue
    if b[0] == "table":
        header, body = b[1], b[2]
        thead = "".join(f"<th>{inline(c)}</th>" for c in header)
        tbody = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in body)
        parts.append(f'<table class="three-line-table"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>')
        last_was_h2 = False
        continue
    if b[0] == "p":
        if in_refs:
            parts.append(f'<p class="ref-item">{inline(b[1])}</p>')
        else:
            parts.append(f'<p>{inline(b[1])}</p>')
        last_was_h2 = False
        continue

if in_refs:
    parts.append('</div>')

body_html = "\n".join(parts)

ABSTRACT = (
    "本文围绕普通计算机环境下的中医药知识查询需求，设计了基于检索增强生成的智能问答系统。"
    "系统采用数据层、检索层、生成层、评测层与交互层五层架构：数据层完成多源语料的清洗、术语归一与向量化；"
    "检索层以 bge 向量召回配合神经重排构建证据上下文；生成层以 Qwen2.5-1.5B-Instruct 为基座，"
    "通过 QLoRA 领域适配实现受约束答案生成；评测层设置基座、仅微调、仅检索增强、微调加检索增强四组对照，"
    "以配对显著性检验量化各模块贡献；交互层提供带来源标注与历史记录检索的本地 Web 问答界面。"
    "对照实验表明，微调主要提升术语覆盖率，检索增强主要降低幻觉密度，二者作用互补而不可相互替代。"
)
KEYWORDS = "检索增强生成；中医药；大语言模型；QLoRA；智能问答；系统设计与实现"

HTML = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="docx-page-size" content="A4">
<title>系统设计章节底稿</title>
<style>{CSS}</style>
</head>
<body>
<section role="cover">
  <div class="cover-body">
    <p class="cover-title">基于RAG的中医药知识智能问答系统设计与实现</p>
    <p class="cover-sub">系统设计章节底稿</p>
  </div>
  <p class="cover-meta">本科毕业设计论文写作参考材料　·　2026年11月</p>
</section>
<section role="body" data-page-restart="1">
<div class="abstract" aria-label="摘要">
  <p class="abstract-heading">摘要</p>
  <p class="abstract-text">{ABSTRACT}</p>
  <p class="keywords"><strong>关键词：</strong>{KEYWORDS}</p>
</div>
{body_html}
</section>
</body>
</html>
"""

OUT.write_text(HTML, encoding="utf-8")
print("saved:", OUT)
print("chars:", len(HTML))
