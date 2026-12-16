# -*- coding: utf-8 -*-
"""语料噪声体检：在清洗前量化 kb_chunks.jsonl 的重复、乱码、繁体、口语化程度。
输出 outputs/corpus_clean/noise_report.json，作为清洗规则的证据。
"""
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import zhconv

CHUNKS = os.path.join(BASE, "data", "kb_chunks.jsonl")
OUT = os.path.join(BASE, "outputs", "corpus_clean")
os.makedirs(OUT, exist_ok=True)

MOJI_RE = re.compile(r"[\ufffdÃÂâçéï¿ÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞß]")
COLLOQUIAL = ["大家", "你们", "咱们", "各位", "对不对", "对吧", "好不好", "听我", "我告诉",
              "这边", "这个东西", "跟大家", "看一下", "知道吧", "是不是啊", "哈"]
NARRATIVE = ["今天", "昨天", "心情", "朋友", "上网", "视频", "婚礼", "手机", "电脑", "新闻", "后来我"]

recs = E.read_jsonl(CHUNKS)
lex = set(json.load(open(os.path.join(BASE, "data", "lexicon.json"), encoding="utf-8")))
rng = random.Random(20261130)
sample = rng.sample(recs, min(4000, len(recs)))

by_src = defaultdict(lambda: Counter())
examples = []

for c in recs:
    t = c.get("text", "") or ""
    n = max(len(t), 1)
    rep = E.repetition_ratio(t, 4)
    moji = len(MOJI_RE.findall(t)) / n * 100
    simp = zhconv.convert(t, "zh-hans")
    trad = sum(1 for a, b in zip(t, simp) if a != b) / n * 100
    col = sum(t.count(k) for k in COLLOQUIAL) / n * 100
    nar = sum(t.count(k) for k in NARRATIVE) / n * 100
    s = by_src[c.get("source", "?")]
    s["n"] += 1
    s["chars"] += n
    s["rep4_sum"] += rep
    s["moji_sum"] += moji
    s["trad_sum"] += trad
    s["col_sum"] += col
    s["nar_sum"] += nar
    s["rep4_bad"] += int(rep > 0.15)
    s["moji_bad"] += int(moji > 0.5)
    s["trad_bad"] += int(trad > 1.0)
    s["col_bad"] += int(col > 0.3)

term_stat = defaultdict(lambda: [0.0, 0])
for c in sample:
    t = c.get("text", "") or ""
    terms = [term for term in lex if len(term) >= 2 and term in t]
    st = term_stat[c.get("source", "?")]
    st[0] += len(terms) / max(len(t), 1) * 100
    st[1] += 1

report = {}
for src, s in sorted(by_src.items(), key=lambda x: -x[1]["n"]):
    n = max(s["n"], 1)
    report[src] = {
        "chunks": s["n"],
        "chars_m": round(s["chars"] / 1e6, 2),
        "avg_rep4": round(s["rep4_sum"] / n, 4),
        "rep4_gt15pct": round(100 * s["rep4_bad"] / n, 2),
        "avg_mojibake_pct": round(s["moji_sum"] / n, 3),
        "mojibake_gt0.5pct": round(100 * s["moji_bad"] / n, 2),
        "avg_traditional_pct": round(s["trad_sum"] / n, 3),
        "traditional_gt1pct": round(100 * s["trad_bad"] / n, 2),
        "avg_colloquial_pct": round(s["col_sum"] / n, 3),
        "colloquial_gt0.3pct": round(100 * s["col_bad"] / n, 2),
        "avg_narrative_pct": round(s["nar_sum"] / n, 3),
        "term_density_per100_sample": round(term_stat[src][0] / max(term_stat[src][1], 1), 3),
    }

with open(os.path.join(OUT, "noise_report.json"), "w", encoding="utf-8") as f:
    json.dump({"total_chunks": len(recs), "sample_for_terms": len(sample),
               "by_source": report}, f, ensure_ascii=False, indent=2)

print(json.dumps(report, ensure_ascii=False, indent=2))
print("\n=== 噪声最大的 8 个块 ===")
ranked = sorted(recs, key=lambda c: -(E.repetition_ratio(c.get("text", ""), 4) +
                                      min(len(MOJI_RE.findall(c.get("text", ""))) / max(len(c.get("text", "")), 1), 1)))[:8]
for c in ranked:
    print(c["source"], "|", c["title"][:30], "|", c["text"][:180].replace("\n", " "))
