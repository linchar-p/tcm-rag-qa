# -*- coding: utf-8 -*-
"""实验A：混合检索权重 α 消融 + 稀疏/稠密单路基线
对应论点：
  - Gao Survey §III-D「Mix/hybrid Retrieval」：稀疏与稠密捕捉不同相关性特征，可互补
  - Wang 2024 Table 9：混合检索 Sh = α·Ss + Sd，α=0.3 最优
输出：outputs/exp_survey/expA_hybrid_alpha.json
"""
import os, sys, time, json
import numpy as np
import torch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "exp_survey")
IDX = os.path.join(BASE, "outputs", "index")
os.makedirs(OUT, exist_ok=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

t0 = time.time()
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
emb = np.load(os.path.join(IDX, "bge_chunks_emb.npy"))
qemb = np.load(os.path.join(IDX, "bge_query_emb.npy"))
qids = json.load(open(os.path.join(IDX, "qids.json"), encoding="utf-8"))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
print(f"块 {len(chunks)}，查询 {len(qids)}，载入 {time.time()-t0:.0f}s", flush=True)

bm = E.BM25([E.bm25_tokenize(c["text"]) for c in chunks])
print(f"BM25 索引 {time.time()-t0:.0f}s", flush=True)

dev = "cuda" if torch.cuda.is_available() else "cpu"
M = torch.from_numpy(emb).to(dev).float()
Q = torch.from_numpy(qemb).to(dev).float()

TOPK = 5
CAND = 10


def norm01(x):
    """归一化到 [0,1]，避免量纲影响 α 的意义（对应 Wang 的归一化 Ss/Sd）"""
    if x.max() <= x.min():
        return x * 0
    return (x - x.min()) / (x.max() - x.min())


def run_alpha(alpha, use_bm25=True, use_dense=True):
    """Sh = α·Ss + (1-α)·Sd 的 top-K 召回，返回 (hit_rate, term_recall, top5 索引列表)"""
    hit, rec, picked_all = 0, [], []
    for qi, qid in enumerate(qids):
        q = items[qid]["question"]
        sc_s = bm.scores(E.bm25_tokenize(q))
        top_s = sorted(range(len(sc_s)), key=lambda i: -sc_s[i])[:CAND]
        sims = (Q[qi:qi + 1] @ M.T)[0]
        top_d = torch.topk(sims, k=CAND).indices.tolist()

        s_map = {i: sc_s[i] for i in top_s}
        d_map = {i: float(sims[i]) for i in top_d}
        allc = set(top_s) | set(top_d)
        s_norm = {i: norm01(np.array([s_map.get(j, 0.0) for j in allc]))[k]
                  for k, i in enumerate(allc)}
        d_norm = {i: norm01(np.array([d_map.get(j, 0.0) for j in allc]))[k]
                  for k, i in enumerate(allc)}

        if use_bm25 and use_dense:
            final = {i: alpha * s_norm[i] + (1 - alpha) * d_norm[i] for i in allc}
        elif use_bm25:
            final = {i: s_norm[i] for i in allc}
        else:
            final = {i: d_norm[i] for i in allc}

        ranked = sorted(final.keys(), key=lambda i: -final[i])[:TOPK]
        picked = [chunks[i] for i in ranked]
        picked_all.append(ranked)
        blob = "".join(c["text"] for c in picked)
        terms = E.extract_terms(items[qid]["reference"], lex)
        got = [t for t in terms if t in blob]
        rec.append(len(got) / len(terms) if terms else 0.0)
        if got:
            hit += 1
    return {
        "hit_rate": round(hit / len(qids), 4),
        "term_recall": round(sum(rec) / len(rec), 4),
        "n": len(qids),
    }, picked_all


results = {}

# ---- 1. α 扫描（含两个单路端点）----
print("\n=== α 扫描（Sh = α·Ss + (1-α)·Sd，top5）===", flush=True)
alpha_rows = []
for alpha in [0.0, 0.2, 0.3, 0.5, 0.7, 1.0]:
    m, _ = run_alpha(alpha)
    tag = "纯稠密" if alpha == 0.0 else ("纯BM25" if alpha == 1.0 else f"α={alpha}")
    row = {"alpha": alpha, "label": tag, **m}
    alpha_rows.append(row)
    print(f"  {tag:8s} hit_rate={m['hit_rate']:.4f}  term_recall={m['term_recall']:.4f}", flush=True)

best = max(alpha_rows, key=lambda r: r["term_recall"])
print(f"  → 最优 α = {best['alpha']}（term_recall {best['term_recall']}）", flush=True)
results["alpha_sweep"] = alpha_rows
results["alpha_best"] = best

# ---- 2. 单路基线对比 ----
print("\n=== 单路 vs 混合 ===", flush=True)
bm_only, _ = run_alpha(1.0, use_bm25=True, use_dense=False)
dn_only, _ = run_alpha(0.0, use_bm25=False, use_dense=True)
hybrid, _ = run_alpha(best["alpha"])
results["single_vs_hybrid"] = {
    "bm25_only": bm_only,
    "dense_only": dn_only,
    f"hybrid_a{best['alpha']}": hybrid,
    "hybrid_gain_term_recall_vs_dense": round(hybrid["term_recall"] - dn_only["term_recall"], 4),
    "hybrid_gain_term_recall_vs_bm25": round(hybrid["term_recall"] - bm_only["term_recall"], 4),
}
print(json.dumps(results["single_vs_hybrid"], ensure_ascii=False, indent=2), flush=True)

# ---- 3. 与现有 RRF 流水线对比 ----
# 现有 prepare_rag_v2.py 用 RRF(k=60) + bge-reranker-v2-m3 + reverse，term_recall=0.4561
results["current_pipeline_rrf_rerank"] = {
    "hit_rate": 1.0, "term_recall": 0.4561,
    "note": "现有基线：BM25+向量RRF(k=60)→bge-reranker-v2-m3→reverse，取自 outputs/eval_v2/retrieval_metrics_ft_rag_v2.json",
    "top_k": 5, "kb_chunks": len(chunks),
}

results["_meta"] = {
    "experiment": "A",
    "paper_ref": ["Gao Survey §III-D Mix/hybrid Retrieval", "Wang 2024 Table 9"],
    "kb_chunks": len(chunks),
    "n_queries": len(qids),
    "embedding_model": "bge-base-zh-v1.5 (CLS pooling, fp16)",
    "seconds": round(time.time() - t0, 1),
}
json.dump(results, open(os.path.join(OUT, "expA_hybrid_alpha.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"\n-> outputs/exp_survey/expA_hybrid_alpha.json  ({time.time()-t0:.0f}s)", flush=True)
