# -*- coding: utf-8 -*-
"""推理端术语引导 A/B：不改模型，只在 prompt 里加入从检索资料抽取的术语要点。

术语只来自【参考资料】，不接触参考答案，避免答案泄露。
两臂同模型、同上下文、同 max_new_tokens=256（与 B0 口径一致）：
  base      : 【参考资料】+【问题】
  termguide : 【参考资料】+【问题】+【作答要点】资料术语清单

输出：outputs/termguide/gen_<tag>_<arm>.jsonl + results_<tag>.json
"""
import argparse
import json
import os
import random
import sys
import time
from collections import Counter

import ahocorasick
import torch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import exp_ab_week as X

DATA = os.path.join(BASE, "data")


def build_lex_automata(lex):
    A = ahocorasick.Automaton()
    for t in lex:
        if len(t) >= 2:
            A.add_word(t, t)
    A.make_automaton()
    return A


def guide_terms(context, A, topn=12):
    cnt = Counter()
    for _, t in A.iter(context):
        cnt[t] += 1
    # 频次优先；同频取较长术语（更有信息量）
    ranked = sorted(cnt.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0]))
    return [t for t, _ in ranked[:topn]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="outputs/retrain_r2/merged")
    ap.add_argument("--tag", default="termguide")
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--seed", type=int, default=20261110)
    ap.add_argument("--ctx", default="rag_contexts_v2.jsonl")
    ap.add_argument("--topn", type=int, default=12)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    OUT = args.out or os.path.join(BASE, "outputs", "termguide")
    os.makedirs(OUT, exist_ok=True)
    model_path = args.model if os.path.isabs(args.model) else os.path.join(BASE, args.model)
    ctx_path = args.ctx if os.path.isabs(args.ctx) else os.path.join(DATA, args.ctx)

    items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
    ctx = {r["qid"]: r for r in E.read_jsonl(ctx_path)}
    lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    A = build_lex_automata(lex)
    idx = sorted(random.Random(args.seed).sample(range(len(items)), min(args.limit, len(items))))
    items = [items[i] for i in idx]
    print(f"评测 {len(items)} 题 | 模型 {model_path} | 上下文 {ctx_path}", flush=True)

    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(
        model_path, dtype=torch.bfloat16, device_map="auto", trust_remote_code=True)
    model.eval()
    model.config.use_cache = True

    results = {}
    for arm in ("base", "termguide"):
        prompts, meta = [], []
        for it in items:
            chunks = ctx.get(it["qid"], {}).get("retrieved", [])[:5]
            context = X.build_context(chunks)
            terms = guide_terms(context, A, args.topn) if arm == "termguide" else []
            user = f"【参考资料】\n{context}\n\n【问题】{it['question']}"
            if terms:
                user += "\n\n【作答要点】请尽量覆盖以下资料中出现的术语：" + "、".join(terms)
            prompts.append({"system": X.SYS_BASE, "user": user})
            ref_terms = E.extract_terms(it["reference"], lex)
            rm = X.retrieval_metrics(chunks, ref_terms, k=3)
            rm["term_recall_at_5"] = X.retrieval_metrics(chunks, ref_terms, k=5)["term_recall_at_k"]
            meta.append({"qid": it["qid"], "question": it["question"],
                         "reference": it["reference"], "context": context,
                         "retr": rm, "guide_terms": terms})
        t0 = time.time()
        outs = X.generate(model, tok, prompts, args.batch, 256)
        recs = []
        for m, o in zip(meta, outs):
            rec = dict(m)
            rec.update(o)
            rec["rougeL_q"] = E.rouge_l(rec["reference"], rec["answer"])["f1"]
            rec["term_coverage_q"] = E.coverage(
                E.extract_terms(rec["reference"], lex), rec["answer"], lex)
            rec["halluc_q"] = len(E.hallucination_terms(
                rec["answer"], rec["reference"], lex, rec["context"]))
            n = len(E.chars(rec["answer"]))
            rec["halluc_density"] = rec["halluc_q"] / n * 1000 if n else 0.0
            rec["trunc_q"] = (len(E.chars(rec["answer"])) /
                              max(len(E.chars(rec["reference"])), 1)) < 0.25
            recs.append(rec)
        with open(os.path.join(OUT, f"gen_{args.tag}_{arm}.jsonl"), "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps({k: v for k, v in r.items() if k != "context"},
                                   ensure_ascii=False) + "\n")
        summ = X.summarize(recs, lex)
        summ["arm"] = arm
        summ["topn"] = args.topn
        summ["wall_seconds"] = round(time.time() - t0, 1)
        results[arm] = summ
        print(json.dumps({k: summ[k] for k in
                          ["rougeL_f1", "term_coverage", "halluc_per_answer",
                           "truncated_ratio", "wall_seconds"]}, ensure_ascii=False), flush=True)

    meta_out = {"tag": args.tag, "seed": args.seed, "n_items": len(items),
                "model": model_path, "ctx": ctx_path, "topn": args.topn}
    with open(os.path.join(OUT, f"results_{args.tag}.json"), "w", encoding="utf-8") as f:
        json.dump({"_meta": meta_out, "arms": results}, f, ensure_ascii=False, indent=2)
    print("saved ->", os.path.join(OUT, f"results_{args.tag}.json"), flush=True)


if __name__ == "__main__":
    main()
