# -*- coding: utf-8 -*-
"""用清洗后的知识块重建 RAG 上下文，口径与 prepare_rag_v2.py 完全一致：
BM25 + bge 向量 RRF → bge-reranker-v2-m3 → top5 reverse 打包。
输出 data/rag_contexts_clean.jsonl，供 eval_retrain.py --ctx 直接读取。
"""
import json
import os
import sys
import time

import numpy as np
import torch
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

DATA = os.path.join(BASE, "data")
IDX = os.path.join(BASE, "outputs", "index")
OUT = os.path.join(BASE, "outputs", "corpus_clean")
EMB_MODEL = os.path.join(BASE, "models", "bge-base-zh-v1.5")
RERANK_MODEL = os.path.join(BASE, "models", "bge-reranker-v2-m3")
os.makedirs(OUT, exist_ok=True)

TOP_K_BM25 = TOP_K_DENSE = 10
CAND, RRF_K, KEEP = 10, 60, 5
BATCH, MAXLEN = 96, 512

t0 = time.time()
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks_clean.jsonl"))
qemb = np.load(os.path.join(IDX, "bge_query_emb.npy"))
qids = json.load(open(os.path.join(IDX, "qids.json"), encoding="utf-8"))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
print(f"清洗块 {len(chunks)}，查询 {len(qids)}，载入 {time.time()-t0:.0f}s", flush=True)

tok = AutoTokenizer.from_pretrained(EMB_MODEL, trust_remote_code=True)
model = AutoModel.from_pretrained(EMB_MODEL, dtype=torch.float16, trust_remote_code=True).cuda().eval()

emb_path = os.path.join(OUT, "bge_chunks_clean_emb.npy")
if os.path.exists(emb_path):
    emb = np.load(emb_path)
    print(f"载入已有清洗块向量 {emb.shape}", flush=True)
else:
    outs = []
    with torch.no_grad():
        for i in range(0, len(chunks), BATCH):
            b = tok([c["text"] for c in chunks[i:i + BATCH]], padding=True, truncation=True,
                    max_length=MAXLEN, return_tensors="pt").to("cuda")
            h = model(**b).last_hidden_state[:, 0]
            h = torch.nn.functional.normalize(h, dim=-1)
            outs.append(h.cpu().numpy().astype(np.float16))
            if (i // BATCH) % 50 == 0:
                print(f"  embed {i+len(b)}/{len(chunks)}", flush=True)
    emb = np.concatenate(outs, 0)
    np.save(emb_path, emb)
    print(f"清洗块向量 {emb.shape} 写入 {emb_path}，耗时 {time.time()-t0:.0f}s", flush=True)
del model
torch.cuda.empty_cache()

bm = E.BM25([E.bm25_tokenize(c["text"]) for c in chunks])
print(f"BM25 索引完成 {time.time()-t0:.0f}s", flush=True)

dev = "cuda"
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

rr_tok = AutoTokenizer.from_pretrained(RERANK_MODEL, trust_remote_code=True)
rr = AutoModelForSequenceClassification.from_pretrained(
    RERANK_MODEL, dtype=torch.float16, trust_remote_code=True).cuda().eval()

pairs, owner = [], []
for qid in qids:
    q = items[qid]["question"]
    for i in cand_idx[qid]:
        pairs.append((q, chunks[i]["text"]))
        owner.append((qid, i))
print(f"待重排 {len(pairs)} 对", flush=True)

scores = []
with torch.no_grad():
    for i in range(0, len(pairs), 64):
        b = pairs[i:i + 64]
        enc = rr_tok([x[0] for x in b], [x[1] for x in b], padding=True, truncation=True,
                     max_length=512, return_tensors="pt").to("cuda")
        scores.extend(rr(**enc).logits.view(-1).float().cpu().tolist())
print(f"重排完成 {time.time()-t0:.0f}s", flush=True)

per_q = {}
for (qid, idx), sc in zip(owner, scores):
    per_q.setdefault(qid, []).append((sc, idx))

out, rec = [], []
hit = 0
for qid in qids:
    ranked = sorted(per_q.get(qid, []), key=lambda x: -x[0])[:KEEP]
    ranked = list(reversed(ranked))
    picked = [chunks[i] for _, i in ranked]
    blob = "".join(c["text"] for c in picked)
    terms = E.extract_terms(items[qid]["reference"], lex)
    got = [t for t in terms if t in blob]
    rr_ = len(got) / len(terms) if terms else 0.0
    rec.append(rr_)
    hit += int(bool(got))
    out.append({
        "qid": qid,
        "context": "\n\n".join(f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked),
        "retrieved": [{"source": c["source"], "title": c["title"], "text": c["text"]} for c in picked],
        "term_recall": round(rr_, 4),
    })

with open(os.path.join(DATA, "rag_contexts_clean.jsonl"), "w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

metrics = {
    "retrieval_top_k": KEEP,
    "retrieval_hit_rate": round(hit / len(qids), 3),
    "retrieval_term_recall": round(sum(rec) / len(rec), 4),
    "avg_context_chars": round(sum(len(r["context"]) for r in out) / len(out), 0),
    "n_queries": len(qids),
    "kb_chunks": len(chunks),
    "pipeline": "清洗语料 → BM25+向量RRF → bge-reranker-v2-m3 → reverse top5",
    "seconds": round(time.time() - t0, 1),
}
with open(os.path.join(OUT, "retrieval_metrics_clean.json"), "w", encoding="utf-8") as f:
    json.dump(metrics, f, ensure_ascii=False, indent=2)
print(json.dumps(metrics, ensure_ascii=False, indent=2), flush=True)
