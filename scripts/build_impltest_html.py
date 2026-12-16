# -*- coding: utf-8 -*-
"""把「系统实现与测试」章节 Markdown 转成学术模板 HTML（供 doc-converter 灌入 docx）。
复用系统设计章节的排版规范：宋体小四首行缩进、三线表、封面 + 正文、页码。
新增代码块支持（工程目录树与算法流程）。
"""
import re, html
from pathlib import Path

MD = Path(r"D:/tcm-ft/outputs/系统实现与测试章节底稿_2026-11-30.md")
OUT = Path(r"C:/Users/24706/WorkBuddy/2026-11-10-15-10-46/output/b5daa5ca-9c69-4b35-b25b-9a2ee17fa9bc/stage2/formatted-系统实现与测试.html")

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
        if not ln.strip():
            i += 1
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", ln)
        if m:
            blocks.append(("h", len(m.group(1)), m.group(2).strip()))
            i += 1
            continue
        if ln.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            blocks.append(("code", "\n".join(code)))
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
            if (not nxt.strip() or re.match(r"^#{1,3}\s", nxt)
                    or nxt.lstrip().startswith("|") or nxt.startswith("```")):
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
  .code-block { font-family: var(--ff-code); font-size: 9.5pt; line-height: 1.35;
      white-space: pre-wrap; text-indent: var(--spacing-none); margin: var(--spacing-md) var(--spacing-none); }
  .references { margin-top: var(--spacing-xl); }
  .ref-item { text-indent: var(--spacing-none); font-size: var(--fs-small); margin-bottom: var(--spacing-sm); }
  code { font-family: var(--ff-code); font-size: var(--fs-body); }
"""

LEAD = {
    "一、实现环境与工程结构": "本章说明系统实现所依赖的软硬件环境、工程目录结构与运行方式，并明确终端命令与脚本配置的边界。",
    "二、核心流程实现": "本章给出在线问答链路、离线训练评测链路与核心接口的实现细节，说明各模块之间的数据流向。",
    "三、交互层与历史记录实现": "本章介绍交互层的界面组织、历史记录库表结构与检索逻辑，并说明面向医学场景的安全提示设计。",
    "四、功能测试": "功能测试分为模块自测、界面检查与端到端联调三层，验证从服务启动到答案生成、来源卡片渲染与历史落库的完整链路。",
    "五、性能测试与消融验证": "本章在统一实验设置下报告四组对照、模块效应、阶段演进、检索天花板与外部验证结果，并如实标注阴性与变坏项。",
    "七、本章小结与后续工作": "本章总结实现与测试的核心结论，并给出在现有约束下可继续推进的完善方向。",
}

title = ""
body_blocks = []
for b in blocks:
    if b[0] == "h" and b[1] == 1:
        title = b[2]
        continue
    body_blocks.append(b)

parts = []
in_refs = False
last_was_h2 = False
for b in body_blocks:
    if b[0] == "h" and b[2].strip() == "参考文献":
        in_refs = True
        parts.append('<div class="references"><h2>参考文献</h2>')
        continue
    if b[0] == "h":
        lvl, txt = b[1], b[2]
        tag = "h2" if lvl == 2 else "h3"
        if tag == "h3" and last_was_h2:
            prev_h2 = next((x for x in reversed(parts) if "<h2>" in x), "")
            m = re.search(r"<h2>(.*?)</h2>", prev_h2)
            key = re.sub(r"<[^>]+>", "", m.group(1)) if m else ""
            parts.append(f'<p class="abstract-text">{inline(LEAD.get(key, "本节介绍相关实现内容。"))}</p>')
        parts.append(f'<{tag}>{inline(txt)}</{tag}>')
        last_was_h2 = (tag == "h2")
        continue
    if b[0] == "code":
        parts.append('<pre class="code-block">' + html.escape(b[1]) + '</pre>')
        last_was_h2 = False
        continue
    if b[0] == "table":
        header, body = b[1], b[2]
        thead = "".join(f"<th>{inline(c)}</th>" for c in header)
        tbody = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in body)
        parts.append(f'<table class="three-line-table"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>')
        last_was_h2 = False
        continue
    if b[0] == "p":
        parts.append(f'<p class="ref-item">{inline(b[1])}</p>' if in_refs else f'<p>{inline(b[1])}</p>')
        last_was_h2 = False

if in_refs:
    parts.append('</div>')
body_html = "\n".join(parts)

ABSTRACT = (
    "本章围绕系统的工程实现与测试验证展开。实现部分说明本机 8GB 显存环境下的软硬件配置、工程目录组织、"
    "在线问答链路与离线训练评测链路，并给出交互层历史记录模块的 SQLite 表结构与检索逻辑。"
    "测试部分分为功能测试与性能测试：功能测试通过模块自测、界面检查与端到端联调，验证服务启动、真实问答生成、"
    "来源卡片渲染与历史落库的完整链路；性能测试在 358 题评测集上构建 2×2 对照矩阵，采用配对 bootstrap 检验量化模块效应。"
    "结果表明，微调显著提升术语覆盖率（+0.0618/+0.0583），检索增强显著降低幻觉密度（−1.47/−2.14 个/千字），二者互补；"
    "检索扩展、语料清洗与术语堆叠均未获显著提升。本章同时如实报告系统边界与阴性结果，"
    "为论文实验与讨论章节提供可直接引用的数据与证据索引。"
)
KEYWORDS = "系统实现；检索增强生成；SQLite；功能测试；消融实验；显著性检验"

HTML = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="docx-page-size" content="A4">
<title>系统实现与测试章节底稿</title>
<style>{CSS}</style>
</head>
<body>
<section role="cover">
  <div class="cover-body">
    <p class="cover-title">基于RAG的中医药知识智能问答系统设计与实现</p>
    <p class="cover-sub">系统实现与测试章节底稿</p>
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
