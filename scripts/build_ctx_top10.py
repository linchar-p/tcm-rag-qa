# -*- coding: utf-8 -*-
"""复用 prepare_rag_v2 的重排缓存，生成 top-10 评测 context（不改动原 top5 文件）。
输出：data/rag_contexts_v2_top10.jsonl + outputs/eval_v2/retrieval_metrics_top10.json
"""
import os, sys, json, time
import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "eval_v2")
IDX = os.path.join(BASE, "outputs", "index")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

t0 = time.time()
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
qids = json.load(open(os.path.join(IDX, "qids.json"), encoding="utf-8"))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
per_q = {k: [(float(a), int(b)) for a, b in v]
         for k, v in json.load(open(os.path.join(IDX, "rerank_q.json"), encoding="utf-8")).items()}
print(f"块 {len(chunks)}，查询 {len(qids)}，重排缓存 {len(per_q)} 题", flush=True)


def build(keep):
    hit = 0; rec = []; out = []
    for qid in qids:
        ranked = sorted(per_q.get(qid, []), key=lambda x: -x[0])[:keep]
        ranked = list(reversed(ranked))
        picked = [chunks[i] for _, i in ranked]
        blob = "".join(c["text"] for c in picked)
        terms = E.extract_terms(items[qid]["reference"], lex)
        got = [t for t in terms if t in blob]
        rec.append(len(got) / len(terms) if terms else 0.0)
        if got: hit += 1
        out.append({"qid": qid,
                    "context": "\n\n".join(f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked),
                    "retrieved": [{"source": c["source"], "title": c["title"], "text": c["text"]} for c in picked],
                    "term_recall": round(rec[-1], 4)})
    m = {"retrieval_top_k": keep,
         "retrieval_hit_rate": round(hit / len(qids), 3),
         "retrieval_term_recall": round(sum(rec) / len(rec), 4),
         "avg_context_chars": round(sum(len(r["context"]) for r in out) / len(out), 0),
         "n_queries": len(qids), "kb_chunks": len(chunks),
         "pipeline": "复用 RRF+bge-reranker 缓存, keep=10",
         "seconds": round(time.time() - t0, 1)}
    return out, m


recs, m = build(10)
with open(os.path.join(DATA, "rag_contexts_v2_top10.jsonl"), "w", encoding="utf-8") as f:
    for r in recs:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
with open(os.path.join(OUT, "retrieval_metrics_top10.json"), "w", encoding="utf-8") as f:
    json.dump(m, f, ensure_ascii=False, indent=2)
print(json.dumps(m, ensure_ascii=False, indent=2), flush=True)
print("-> data/rag_contexts_v2_top10.jsonl", flush=True)
