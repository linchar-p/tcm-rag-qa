# -*- coding: utf-8 -*-
"""RAG v2：BM25 + 向量混合检索(RRF) → bge-reranker 精排 → reverse 重打包
输出：data/rag_contexts_v2.jsonl (top5) / data/rag_contexts_v2_k3.jsonl (top3)
      outputs/eval_v2/retrieval_metrics_ft_rag_v2*.json
"""
import os, sys, time, json
import numpy as np
import torch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "eval_v2")
IDX = os.path.join(BASE, "outputs", "index")
RERANK_MODEL = os.path.join(BASE, "models", "bge-reranker-v2-m3")
TOP_K_BM25, TOP_K_DENSE = 10, 10
CAND, RRF_K = 10, 60

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
from transformers import AutoTokenizer, AutoModelForSequenceClassification

os.makedirs(OUT, exist_ok=True)
t0 = time.time()

chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
emb = np.load(os.path.join(IDX, "bge_chunks_emb.npy"))
qemb = np.load(os.path.join(IDX, "bge_query_emb.npy"))
qids = json.load(open(os.path.join(IDX, "qids.json"), encoding="utf-8"))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
print(f"块 {len(chunks)}，查询 {len(qids)}，载入 {time.time()-t0:.0f}s", flush=True)

t1 = time.time()
bm = E.BM25([E.bm25_tokenize(c["text"]) for c in chunks])
print(f"BM25 索引 {time.time()-t1:.0f}s", flush=True)

dev = "cuda" if torch.cuda.is_available() else "cpu"
M = torch.from_numpy(emb).to(dev).float()
Q = torch.from_numpy(qemb).to(dev).float()

cand_idx = {}
for qi, qid in enumerate(qids):
    q = items[qid]["question"]
    sc_s = bm.scores(E.bm25_tokenize(q))
    sp = sorted(range(len(sc_s)), key=lambda i: -sc_s[i])[:TOP_K_BM25]
    sims = (Q[qi:qi + 1] @ M.T)[0]
    dn = torch.topk(sims, k=TOP_K_DENSE).indices.tolist()
    rrf = {}
    for r, i in enumerate(sp):
        rrf[i] = rrf.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
    for r, i in enumerate(dn):
        rrf[i] = rrf.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
    cand_idx[qid] = sorted(rrf.keys(), key=lambda i: -rrf[i])[:CAND]
print(f"RRF 融合完成 {time.time()-t0:.0f}s", flush=True)

CACHE = os.path.join(IDX, "rerank_q.json")
per_q = None
if os.path.exists(CACHE):
    try:
        per_q = {k: [(float(a), int(b)) for a, b in v]
                 for k, v in json.load(open(CACHE, encoding="utf-8")).items()}
        print(f"载入重排缓存 {len(per_q)} 题，跳过重排", flush=True)
    except Exception:
        per_q = None

if per_q is None:
    tok = AutoTokenizer.from_pretrained(RERANK_MODEL, trust_remote_code=True)
    rr = AutoModelForSequenceClassification.from_pretrained(
        RERANK_MODEL, dtype=torch.float16, trust_remote_code=True).cuda().eval()
    print(f"重排模型载入 {time.time()-t0:.0f}s", flush=True)
    pairs, owner = [], []
    for qid in qids:
        q = items[qid]["question"]
        for i in cand_idx[qid]:
            pairs.append((q, chunks[i]["text"]))
            owner.append((qid, i))
    print(f"待重排 {len(pairs)} 对", flush=True)
    scores = []
    B = 64
    with torch.no_grad():
        for i in range(0, len(pairs), B):
            b = pairs[i:i + B]
            enc = tok([x[0] for x in b], [x[1] for x in b], padding=True, truncation=True,
                      max_length=512, return_tensors="pt").to("cuda")
            out = rr(**enc).logits.view(-1).float()
            scores.extend(out.cpu().tolist())
            if (i // B) % 10 == 0:
                print(f"  rerank {i+len(b)}/{len(pairs)}", flush=True)
    per_q = {}
    for (qid, idx), sc in zip(owner, scores):
        per_q.setdefault(qid, []).append((sc, idx))
    json.dump({k: [[a, b] for a, b in v] for k, v in per_q.items()},
              open(CACHE, "w", encoding="utf-8"))
    print(f"重排缓存写入 {CACHE}", flush=True)


def build(keep):
    hit = 0; rec = []; out = []
    for qid in qids:
        ranked = sorted(per_q.get(qid, []), key=lambda x: -x[0])[:keep]
        ranked = list(reversed(ranked))          # reverse：最相关放最后、离问题最近
        picked = [chunks[i] for _, i in ranked]
        blob = "".join(c["text"] for c in picked)
        terms = E.extract_terms(items[qid]["reference"], lex)
        got = [t for t in terms if t in blob]
        rec.append(len(got) / len(terms) if terms else 0.0)
        if got:
            hit += 1
        out.append({"qid": qid,
                    "context": "\n\n".join(f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked),
                    "retrieved": [{"source": c["source"], "title": c["title"], "text": c["text"]} for c in picked],
                    "term_recall": round(rec[-1], 4)})
    m = {"retrieval_top_k": keep,
         "retrieval_hit_rate": round(hit / len(qids), 3),
         "retrieval_term_recall": round(sum(rec) / len(rec), 4),
         "avg_context_chars": round(sum(len(r["context"]) for r in out) / len(out), 0),
         "n_queries": len(qids), "kb_chunks": len(chunks),
         "pipeline": "BM25+向量RRF → bge-reranker-v2-m3 → reverse",
         "cand_size": CAND, "rrf_k": RRF_K, "seconds": round(time.time() - t0, 1)}
    return out, m


for keep, fname, mname in [(5, "rag_contexts_v2.jsonl", "retrieval_metrics_ft_rag_v2.json"),
                            (3, "rag_contexts_v2_k3.jsonl", "retrieval_metrics_ft_rag_v2_k3.json")]:
    recs, m = build(keep)
    with open(os.path.join(DATA, fname), "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, mname), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
    print(json.dumps(m, ensure_ascii=False, indent=2), flush=True)
    print(f"-> data/{fname}", flush=True)
