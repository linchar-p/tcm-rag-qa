# -*- coding: utf-8 -*-
"""预计算 RAG 检索上下文（独立进程，避免 BM25 索引常驻内存拖慢生成）
输出: data/rag_contexts.jsonl（每题 top-k 片段）+ outputs/eval_v2/retrieval_metrics.json
"""
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "eval_v2")
TOP_K = 5

t0 = time.time()
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
toks = [E.bm25_tokenize(c["text"]) for c in chunks]
bm = E.BM25(toks)
print(f"BM25 索引: {len(chunks)} 块 / {time.time()-t0:.0f}s", flush=True)

lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
hit = 0
recalls = []
out = []
for it in items:
    sc = bm.scores(E.bm25_tokenize(it["question"]))
    order = sorted(range(len(sc)), key=lambda i: -sc[i])[:TOP_K]
    picked = [chunks[i] for i in order]
    blob = "".join(c["text"] for c in picked)
    terms = E.extract_terms(it["reference"], lex)
    got = [t for t in terms if t in blob]
    recalls.append(len(got) / len(terms) if terms else 0.0)
    if got:
        hit += 1
    out.append({"qid": it["qid"],
                "context": "\n\n".join(f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked),
                "retrieved": [{"source": c["source"], "title": c["title"], "text": c["text"]} for c in picked],
                "term_recall": round(recalls[-1], 4)})
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(DATA, "rag_contexts.jsonl"), "w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
m = {"retrieval_top_k": TOP_K, "kb_chunks": len(chunks),
     "retrieval_hit_rate": round(hit / len(items), 3),
     "retrieval_term_recall": round(sum(recalls) / len(recalls), 4),
     "n_queries": len(items), "index_seconds": round(time.time() - t0, 1)}
with open(os.path.join(OUT, "retrieval_metrics.json"), "w", encoding="utf-8") as f:
    json.dump(m, f, ensure_ascii=False, indent=2)
print(json.dumps(m, ensure_ascii=False, indent=2))
print("-> data/rag_contexts.jsonl")
