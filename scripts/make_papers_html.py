# -*- coding: utf-8 -*-
"""生成自包含 HTML 预览：幻灯片图片 base64 内嵌 + 逐页讲稿"""
import os, base64, re
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SL = os.path.join(BASE, "outputs", "ppt_papers", "slides")
NOTES = os.path.join(BASE, "outputs", "文献精读与改进方案_讲稿.md")
OUT = os.path.join(BASE, "outputs", "文献精读与改进方案_预览.html")

# 解析讲稿：按 "## 第 N 页" 切块
md = open(NOTES, encoding="utf-8").read()
parts = re.split(r"\n## ", md)
notes = {}
for p in parts[1:]:
    m = re.match(r"第 (\d+) 页 · (.+)", p.split("\n")[0])
    if m:
        notes[int(m.group(1))] = (m.group(2), p.split("\n", 1)[1].strip())

try:
    import markdown as md_lib
    md_html = True
except Exception:
    md_html = False

cards = []
for i in range(1, 15):
    p = os.path.join(SL, f"slide_{i:02d}.png")
    if not os.path.exists(p):
        continue
    b64 = base64.b64encode(open(p, "rb").read()).decode()
    title, body = notes.get(i, ("", ""))
    if md_html:
        b = md_lib.markdown(body, extensions=["tables", "fenced_code"])
    else:
        b = "<pre>" + body.replace("&", "&amp;").replace("<", "&lt;") + "</pre>"
    cards.append(f"""<section class="s">
  <div class="row">
    <div class="slide"><img src="data:image/png;base64,{b64}" alt="slide {i}"></div>
    <div class="note"><h3>第 {i} 页 · {title}</h3>{b}</div>
  </div>
</section>""")

css = """
body{font-family:"Microsoft YaHei","Segoe UI",sans-serif;max-width:1400px;margin:0 auto;padding:30px 36px;
     color:#2B2B2B;line-height:1.75;background:#F7F9FB;}
h1{color:#1F3A5F;font-size:28px;border-bottom:3px solid #1F3A5F;padding-bottom:10px;}
h2{color:#1F3A5F;font-size:20px;margin:32px 0 12px;border-left:5px solid #1F3A5F;padding-left:12px;}
h3{color:#5B7C99;font-size:16px;margin:0 0 10px;}
.s{background:#fff;border:1px solid #E1E7EE;border-radius:6px;padding:18px;margin-bottom:22px;
   box-shadow:0 1px 3px rgba(31,58,95,.06);}
.row{display:flex;gap:22px;align-items:flex-start;}
.slide{flex:0 0 700px;}
.slide img{width:700px;border:1px solid #E1E7EE;border-radius:4px;}
.note{flex:1;font-size:13.5px;color:#3A3A3A;max-height:none;}
.note table{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0;}
.note th{background:#1F3A5F;color:#fff;padding:7px 9px;border:1px solid #1F3A5F;text-align:left;}
.note td{padding:6px 9px;border:1px solid #D6DEE8;}
.note tr:nth-child(even) td{background:#F2F5F8;}
.note code{background:#F2F5F8;padding:2px 5px;border-radius:3px;font-family:Consolas,monospace;font-size:12px;}
.note ul,.note ol{padding-left:22px;}
.note blockquote{border-left:4px solid #5B7C99;background:#F7F9FB;margin:10px 0;padding:8px 14px;color:#4A5568;}
@media (max-width:1200px){.row{flex-direction:column;}.slide{flex:none;}.slide img{width:100%;}}
"""
html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>文献精读与改进方案 · PPT 预览与讲稿</title><style>{css}</style></head><body>
<h1>文献精读与改进方案 —— PPT 预览与逐页讲稿</h1>
<p style="color:#5B7C99">基于 RAG 的中医药知识智能问答系统 ｜ Wang et al. 2024 (EMNLP) &amp; Li et al. 2025 (ACL) ｜ 2026-11-02</p>
{''.join(cards)}
</body></html>"""
open(OUT, "w", encoding="utf-8").write(html)
print("html ->", OUT, "%.0f KB" % (os.path.getsize(OUT) / 1024))
