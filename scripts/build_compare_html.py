# -*- coding: utf-8 -*-
"""
把 answers_base.jsonl / answers_ft.jsonl + eval_questions.json
渲染成一张可直接用浏览器打开的「微调前 vs 微调后」对照演示页。
产出: outputs/comparison.html （数据内嵌，离线可用、可拷走演示）
"""
import json, os, re, html

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs")


def load_jsonl(p):
    if not os.path.exists(p):
        return []
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def kwset(text):
    return set(re.findall(r"[一-龥]{2,4}", text or ""))


def coverage(ans, ref):
    rk = kwset(ref)
    if not rk:
        return 0.0
    return round(len(rk & kwset(ans)) / len(rk), 3)


def highlight(text, kws, cls):
    t = html.escape(text)
    for kw in sorted(kws, key=len, reverse=True):
        ke = html.escape(kw)
        if ke:
            t = t.replace(ke, f'<span class="{cls}">{ke}</span>')
    return t


def metrics(rows):
    n = len(rows) or 1
    return (
        round(sum(len(r["answer"]) for r in rows) / n, 1),
        round(sum(coverage(r["answer"], r["reference"]) for r in rows) / n, 3),
        round(sum(r["tokens_per_sec"] for r in rows) / n, 2),
    )


base = load_jsonl(os.path.join(OUT, "answers_base.jsonl"))
ft = load_jsonl(os.path.join(OUT, "answers_ft.jsonl"))
ev = {q["id"]: q for q in json.load(open(os.path.join(BASE, "data", "eval_questions.json"), encoding="utf-8"))}
bmap = {r["id"]: r for r in base}
fmap = {r["id"]: r for r in ft}

bl, bc, bt = metrics(base)
fl, fc, ft_ = metrics(ft)
cov_gain = round(fc - bc, 3)

cards = []
for qid in sorted(set(bmap) & set(fmap)):
    b, f = bmap[qid], fmap[qid]
    ref = b.get("reference", "") or f.get("reference", "")
    kws = list(kwset(ref))
    bcv, fcv = coverage(b["answer"], ref), coverage(f["answer"], ref)
    delta = round(fcv - bcv, 3)
    if delta > 0:
        verdict, vcls = "更贴合标准答案", "good"
    elif delta < 0:
        verdict, vcls = "略低于基座", "bad"
    else:
        verdict, vcls = "持平", "flat"
    cards.append({
        "id": qid, "q": b["question"], "ref": ref,
        "b": highlight(b["answer"], kws, "hit-base"),
        "f": highlight(f["answer"], kws, "hit-ft"),
        "bcv": bcv, "fcv": fcv, "delta": delta, "verdict": verdict, "vcls": vcls,
    })

# 重点示例：覆盖率提升最大的前 3 个
top = sorted(cards, key=lambda c: c["delta"], reverse=True)[:3]

css = """
* { box-sizing: border-box; }
body { margin:0; font-family:"Microsoft YaHei",sans-serif; background:#f5f3ee; color:#1a1a2e; }
header { background:#1a1a2e; color:#fff; padding:22px 32px; }
header h1 { margin:0; font-size:24px; font-weight:600; }
header p { margin:6px 0 0; color:#bbb; font-size:14px; }
.stats { display:flex; gap:14px; flex-wrap:wrap; padding:18px 32px; background:#fff; border-bottom:3px solid #b02a2a; }
.stat { background:#faf8f4; border:1px solid #e3ddd0; border-radius:10px; padding:12px 18px; min-width:150px; }
.stat .k { font-size:12px; color:#777; }
.stat .v { font-size:20px; font-weight:600; margin-top:4px; }
.stat .v.up { color:#166b6b; }
.legend { padding:10px 32px; font-size:13px; color:#555; }
.legend b.b { color:#b06a2a; } .legend b.f { color:#166b6b; }
.section { padding:6px 32px 4px; font-size:15px; font-weight:600; color:#b02a2a; }
.card { background:#fff; border:1px solid #ddd; border-radius:12px; margin:12px 32px 18px; padding:16px 18px; box-shadow:0 1px 3px rgba(0,0,0,.05); }
.q { font-size:16px; font-weight:600; color:#b02a2a; margin-bottom:6px; }
.ref { font-size:13px; color:#777; background:#faf8f4; border-left:3px solid #ccc; padding:6px 10px; margin-bottom:10px; }
.cols { display:flex; gap:16px; }
.col { flex:1; border-radius:10px; padding:12px 14px; font-size:14px; line-height:1.7; }
.col h3 { margin:0 0 8px; font-size:14px; }
.base { background:#fdf3ea; border:1px solid #eccdb0; }
.ft { background:#eef6ef; border:1px solid #bfe0c6; }
.hit-base { background:#f6c98a; border-radius:3px; padding:0 1px; }
.hit-ft { background:#9fd9b4; border-radius:3px; padding:0 1px; }
.badge { display:inline-block; font-size:12px; padding:2px 10px; border-radius:20px; margin-top:10px; }
.good { background:#e3f0e3; color:#166b6b; }
.bad { background:#fbe3e3; color:#a32d2d; }
.flat { background:#eee; color:#555; }
.meta { font-size:12px; color:#888; margin-top:8px; }
footer { padding:18px 32px 40px; color:#999; font-size:12px; }
"""

def card_html(c, is_top):
    tag = ' style="border:2px solid #b02a2a;"' if is_top else ""
    return f"""<div class="card"{tag}>
<div class="q">Q{c['id']}：{html.escape(c['q'])}</div>
<div class="ref">标准参考（片段）：{html.escape(c['ref'][:120])}</div>
<div class="cols">
  <div class="col base"><h3>微调前（基座）</h3>{c['b']}
    <div class="meta">覆盖率 {c['bcv']:.3f}</div></div>
  <div class="col ft"><h3>微调后（QLoRA）</h3>{c['f']}
    <div class="meta">覆盖率 {c['fcv']:.3f}</div></div>
</div>
<span class="badge {c['vcls']}">{c['verdict']}（覆盖率 {c['delta']:+.3f}）</span>
</div>"""


html_top = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>中医药问答 · 微调前 vs 微调后 对照演示</title><style>{css}</style></head><body>
<header><h1>中医药大模型问答 · 微调前 vs 微调后 对照演示</h1>
<p>同一批 20 道评测题，分别由基座（微调前）与 QLoRA 微调后模型作答；绿色高亮 = 命中标准答案关键词</p></header>
<div class="stats">
  <div class="stat"><div class="k">参考答案关键词覆盖率</div><div class="v up">{bc:.3f} → {fc:.3f} (+{cov_gain:.3f})</div></div>
  <div class="stat"><div class="k">平均回答长度</div><div class="v">{bl:.0f} 字 → {fl:.0f} 字</div></div>
  <div class="stat"><div class="k">平均响应速度</div><div class="v">{bt:.1f} → {ft_:.1f} tok/s</div></div>
  <div class="stat"><div class="k">评测题数</div><div class="v">{len(cards)} 题</div></div>
</div>
<div class="legend">配色说明：<b class="b">橙色块=微调前（基座）</b>，<b class="f">绿色块=微调后</b>；高亮词为标准答案关键词，命中越多越准。重点示例见下方置顶。</div>
"""

html_mid = '<div class="section">★ 重点示例（覆盖率提升最大）</div>'
for c in top:
    html_mid += card_html(c, True)

html_mid += '<div class="section">全部 20 题对照</div>'
for c in cards:
    if c in top:
        continue
    html_mid += card_html(c, False)

html_bot = f"""<footer>数据来源：outputs/answers_base.jsonl（微调前）与 outputs/answers_ft.jsonl（微调后），由 test_compare.py 在本机 RTX 4060 上实测生成。本页为离线静态演示页，可连同 outputs/ 目录一并拷贝用于答辩。</footer></body></html>"""


def card_html(c, is_top):
    tag = ' style="border:2px solid #b02a2a;"' if is_top else ""
    return f"""<div class="card"{tag}>
<div class="q">Q{c['id']}：{html.escape(c['q'])}</div>
<div class="ref">标准参考（片段）：{html.escape(c['ref'][:120])}</div>
<div class="cols">
  <div class="col base"><h3>微调前（基座）</h3>{c['b']}
    <div class="meta">覆盖率 {c['bcv']:.3f}</div></div>
  <div class="col ft"><h3>微调后（QLoRA）</h3>{c['f']}
    <div class="meta">覆盖率 {c['fcv']:.3f}</div></div>
</div>
<span class="badge {c['vcls']}">{c['verdict']}（覆盖率 {c['delta']:+.3f}）</span>
</div>"""


page = html_top + html_mid + html_bot
with open(os.path.join(OUT, "comparison.html"), "w", encoding="utf-8") as f:
    f.write(page)
print("comparison.html saved, cards:", len(cards), "top:", [c["id"] for c in top])
