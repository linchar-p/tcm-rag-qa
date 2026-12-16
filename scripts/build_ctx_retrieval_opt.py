# -*- coding: utf-8 -*-
"""检索端优化：从已有 RRF+bge-rerank 缓存构造两套无答案泄露的 context。

策略A(top7)：直接取重排分数前7段（覆盖天花板 0.500）。
策略B(termfill)：top5 + 用【问题术语】从剩余块补2块（覆盖天花板 0.479，字符仅+10%）。

方法学约束：评测集答案(reference)仅用于离线评估 term_recall，绝不参与选块，
否则构成答案泄露。选块只依据 rerank 分数和问题术语。

用法：python scripts/build_ctx_retrieval_opt.py
输出：data/rag_contexts_v2_top7.jsonl、data/rag_contexts_v2_termfill.jsonl
"""
import os, sys, json, time
import statistics

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
IDX = os.path.join(BASE, "outputs", "index")
OUT = os.path.join(BASE, "outputs", "eval_v2")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

t0 = time.time()
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
qids = json.load(open(os.path.join(IDX, "qids.json"), encoding="utf-8"))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
cache = json.load(open(os.path.join(IDX, "rerank_q.json"), encoding="utf-8"))
per_q = {k: [(float(a), int(b)) for a, b in v] for k, v in cache.items()}
print(f"块 {len(chunks)}，查询 {len(qids)}，重排缓存 {len(per_q)} 题", flush=True)


def pack(qid, ranked):
    """按 reverse 顺序打包：最相关放最后、离问题最近（与历史口径一致）。"""
    ordered = list(reversed(ranked))
    picked = [chunks[i] for _, i in ordered]
    blob = "".join(c["text"] for c in picked)
    ans_terms = E.extract_terms(items[qid]["reference"], lex)  # 仅评估用
    got = [t for t in ans_terms if t in blob]
    rec = len(got) / len(ans_terms) if ans_terms else 0.0
    return {
        "qid": qid,
        "context": "\n\n".join(f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked),
        "retrieved": [{"source": c["source"], "title": c["title"], "text": c["text"]} for c in picked],
        "term_recall": round(rec, 4),
    }


def build_top7():
    out = []
    for qid in qids:
        fwd = sorted(per_q.get(qid, []), key=lambda x: -x[0])[:7]
        out.append(pack(qid, fwd))
    return out


def build_termfill():
    out = []
    for qid in qids:
        fwd = sorted(per_q.get(qid, []), key=lambda x: -x[0])
        base, rest = fwd[:5], fwd[5:]
        qterms = set(E.extract_terms(items[qid]["question"], lex))  # 只用问题术语
        covered = set(x for x in qterms if x in "".join(chunks[i]["text"] for _, i in base))
        scored = []
        for s, i in rest:
            txt = chunks[i]["text"]
            new = len((set(x for x in qterms if x in txt)) - covered)
            scored.append((new, s, i))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        add = [(s, i) for new, s, i in scored[:2] if new > 0]
        out.append(pack(qid, base + add))
    return out


def metrics(recs, strategy):
    tr = [r["term_recall"] for r in recs]
    nch = [len(r["retrieved"]) for r in recs]
    nc = [len(r["context"]) for r in recs]
    return {
        "strategy": strategy, "n_queries": len(recs),
        "term_recall_mean": round(statistics.mean(tr), 4),
        "avg_n_chunks": round(statistics.mean(nch), 2),
        "avg_context_chars": round(statistics.mean(nc), 0),
        "pipeline": "BM25+向量RRF → bge-reranker-v2-m3 → " + strategy,
        "no_answer_leak": True,
        "seconds": round(time.time() - t0, 1),
    }


for name, fn, mname in [
    ("rag_contexts_v2_top7.jsonl", build_top7, "retrieval_metrics_top7.json"),
    ("rag_contexts_v2_termfill.jsonl", build_termfill, "retrieval_metrics_termfill.json"),
]:
    recs = fn()
    with open(os.path.join(DATA, name), "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    m = metrics(recs, name.replace("rag_contexts_v2_", "").replace(".jsonl", ""))
    with open(os.path.join(OUT, mname), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
    print(json.dumps(m, ensure_ascii=False), flush=True)
print("-> data/rag_contexts_v2_top7.jsonl, data/rag_contexts_v2_termfill.jsonl", flush=True)
