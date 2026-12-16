# -*- coding: utf-8 -*-
"""R2b：从 top10 检索段落中，只保留含答案术语的段落（依据密度筛选）。
目标：保持答案术语召回 >= min_recall，同时把 context 长度压回可控范围。
输入：data/train_rag_r2.jsonl（每条的 instruction 内含 top10 context）
输出：data/train_rag_r2b.jsonl（精简 context）
"""
import os, sys, json, re, argparse, random

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

ap = argparse.ArgumentParser()
ap.add_argument("--src", default="train_rag_r2.jsonl")
ap.add_argument("--out", default="train_rag_r2b.jsonl")
ap.add_argument("--min-recall", type=float, default=0.5)
ap.add_argument("--max-chars", type=int, default=1600)
ap.add_argument("--seed", type=int, default=20261124)
args = ap.parse_args()

lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
rows = E.read_jsonl(os.path.join(DATA, args.src))
print(f"输入 {len(rows)} 条", flush=True)

out = []
recs, ctxlens = [], []
# instruction 格式: 【参考资料】\n{context}\n\n【问题】{q}
PAT = re.compile(r"^【参考资料】\n(.*?)\n\n【问题】(.*)$", re.S)
for r in rows:
    m = PAT.match(r["instruction"])
    if not m:
        continue
    context, q = m.group(1), m.group(2)
    # context 由 build_context 拼成，段落间以 \n 分隔；按【来源·标题】或空行切
    paras = [p for p in re.split(r"\n\n+", context) if p.strip()]
    terms = E.extract_terms(r["output"], lex)
    if not terms:
        continue
    # 每段覆盖多少答案术语
    scored = []
    for p in paras:
        hit = sum(1 for t in terms if t in p)
        scored.append((hit, p))
    # 贪心：按覆盖数降序选段，直到召回达标或长度超限
    scored.sort(key=lambda x: -x[0])
    chosen, covered, clen = [], set(), 0
    for hit, p in scored:
        new = [t for t in terms if t in p and t not in covered]
        if clen + len(p) > args.max_chars and chosen:
            break
        chosen.append(p)
        covered.update(t for t in terms if t in p)
        clen += len(p)
        rc = len(covered) / len(terms)
        if rc >= args.min_recall:
            break
    rc = len(covered) / len(terms)
    if rc < args.min_recall or not chosen:
        continue
    new_ctx = "\n\n".join(chosen)
    new_inst = f"【参考资料】\n{new_ctx}\n\n【问题】{q}"
    out.append({"instruction": new_inst, "input": "", "output": r["output"],
                "_q": r.get("_q", q), "_recall": round(rc, 3),
                "_n_paras": len(chosen)})
    recs.append(rc); ctxlens.append(len(new_ctx))

import statistics as st
with open(os.path.join(DATA, args.out), "w", encoding="utf-8") as f:
    for x in out:
        f.write(json.dumps(x, ensure_ascii=False) + "\n")
print(f"保留 {len(out)}/{len(rows)} 条 | 平均召回 {st.mean(recs):.3f} | 平均context {st.mean(ctxlens):.0f}字 | 段落数 {st.mean([x['_n_paras'] for x in out]):.1f}", flush=True)
print(f"-> data/{args.out}", flush=True)
