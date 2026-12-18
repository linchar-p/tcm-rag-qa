# -*- coding: utf-8 -*-
"""离线比较多种检索选块策略的术语召回天花板。

方法学约束（无答案泄漏）：
  选块只依据 rerank 分数 + 【问题】术语；
  参考答案术语只用于离线评估 term_recall，绝不参与选块。

策略：
  S0 baseline : rerank 前5（现状）
  S1 termtop5 : 在 top10 内按「问题术语命中数」重排，取前5（不增加块数/长度）
  S2 hybrid5  : rerank 名次 + 问题术语命中的加权分，取前5
  S3 top5+fill: rerank 前5 + 用问题术语从剩余块补2块（=旧 termfill，作为对照）
  S4 top8     : rerank 前8（长度换覆盖的参照）

输出：各策略 term_recall（用参考答案评估）、上下文字符数、块数。
"""
import os, sys, json, statistics
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import eval_lib as E

DATA = os.path.join(BASE, "data")
IDX = os.path.join(BASE, "outputs", "index")
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
qids = json.load(open(os.path.join(IDX, "qids.json"), encoding="utf-8"))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
cache = json.load(open(os.path.join(IDX, "rerank_q.json"), encoding="utf-8"))
per_q = {k: [(float(a), int(b)) for a, b in v] for k, v in cache.items()}


def recall(qid, picked_idx):
    blob = "".join(chunks[i]["text"] for i in picked_idx)
    ref_terms = E.extract_terms(items[qid]["reference"], lex)
    got = [t for t in ref_terms if t in blob]
    return (len(got) / len(ref_terms)) if ref_terms else 0.0


def pack_chars(idx):
    return sum(len(chunks[i]["text"]) for i in idx)


results = {k: [] for k in ["S0_top5", "S1_termtop5", "S2_hybrid5", "S3_top5fill", "S4_top8"]}

for qid in qids:
    fwd = sorted(per_q.get(qid, []), key=lambda x: -x[0])  # (score, idx) 降序
    if len(fwd) < 5:
        continue
    qterms = set(E.extract_terms(items[qid]["question"], lex))
    qblob = set(t for t in qterms if len(t) >= 2)

    def qhit(i):
        return len([t for t in qblob if t in chunks[i]["text"]])

    # S0
    results["S0_top5"].append((recall(qid, [i for _, i in fwd[:5]]), pack_chars([i for _, i in fwd[:5]]), 5))
    # S1: 纯问题术语命中数重排，rerank分数破平
    s1 = sorted(fwd, key=lambda x: (-qhit(x[1]), -x[0]))[:5]
    results["S1_termtop5"].append((recall(qid, [i for _, i in s1]), pack_chars([i for _, i in s1]), 5))
    # S2: 混合分 = rerank名次分 + 术语命中（名次0得5分,依次递减）
    s2 = sorted(fwd, key=lambda x: (-(max(0, 6 - fwd.index(x)) * 0.3 + qhit(x[1])), -x[0]))[:5]
    results["S2_hybrid5"].append((recall(qid, [i for _, i in s2]), pack_chars([i for _, i in s2]), 5))
    # S3: top5 + 问题术语补2（旧 termfill）
    base = fwd[:5]; rest = fwd[5:]
    covered = set(t for t in qblob if t in "".join(chunks[i]["text"] for _, i in base))
    scored = sorted(((len([t for t in qblob if t in chunks[i]["text"]]) - len([t for t in covered if t in chunks[i]["text"]]), s, i) for s, i in rest),
                    key=lambda x: (-x[0], -x[1]))
    add = [(s, i) for new, s, i in scored[:2] if new > 0]
    s3 = base + add
    results["S3_top5fill"].append((recall(qid, [i for _, i in s3]), pack_chars([i for _, i in s3]), len(s3)))
    # S4: top8
    results["S4_top8"].append((recall(qid, [i for _, i in fwd[:8]]), pack_chars([i for _, i in fwd[:8]]), 8))

print("策略           召回天花板  上下文字符  块数  相对S0")
base_rec = statistics.mean(x[0] for x in results["S0_top5"])
for k, v in results.items():
    r = statistics.mean(x[0] for x in v)
    c = statistics.mean(x[1] for x in v)
    n = statistics.mean(x[2] for x in v)
    print("%-14s  %.4f     %6.0f     %.2f   %+.4f" % (k, r, c, n, r - base_rec))
