# -*- coding: utf-8 -*-
"""重训模型评测：加载指定模型，在固定 120 题上逐指标计算。

可对比：
  --model 旧 merged 模型  vs  新重训 merged 模型
  --arms B0,A,B,AB 与 exp_ab_week.py 同口径（A=查询理解，B=生成端约束）
输出 results_<tag>.json + gen_<tag>_<arm>.jsonl，指标带方向标注。

用法：
  python scripts/eval_retrain.py --model outputs/qwen25-tcm-lora-merged \
      --tag old --limit 120 --batch 8
  python scripts/eval_retrain.py --model outputs/retrain_r1/merged \
      --tag r1 --limit 120 --batch 8
"""
import argparse
import json
import os
import random
import sys
import time
from collections import Counter

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import exp_ab_week as X  # 复用完全一致的 prompt/指标函数

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--arms", default="B0,A,B,AB")
    ap.add_argument("--seed", type=int, default=20261110)
    ap.add_argument("--out", default="")
    ap.add_argument("--ctx", default="", help="自定义 rag context 文件（如 top10），默认 rag_contexts_v2.jsonl")
    ap.add_argument("--ctx-k", type=int, default=5, help="每题取前 K 段参考资料（默认5，保持历史口径；设10则真正用top10）")
    ap.add_argument("--no-ctx", action="store_true",
                    help="不注入任何参考资料，user 仅含问题；用于补跑『纯基座/微调但无RAG』对照格")
    args = ap.parse_args()
    OUT = args.out or os.path.join(BASE, "outputs", "retrain_r1", "eval")
    os.makedirs(OUT, exist_ok=True)

    model_path = args.model if os.path.isabs(args.model) else os.path.join(BASE, args.model)
    items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
    ctx_path = args.ctx if os.path.isabs(args.ctx) else os.path.join(DATA, args.ctx or "rag_contexts_v2.jsonl")
    ctx = {r["qid"]: r for r in E.read_jsonl(ctx_path)}
    print(f"  context 来源: {ctx_path} (每题 {len(next(iter(ctx.values())).get('retrieved',[]))} 段)", flush=True)
    lexicon = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    idx = sorted(random.Random(args.seed).sample(range(len(items)), min(args.limit, len(items))))
    items = [items[i] for i in idx]
    print(f"[{args.tag}] 评测 {len(items)} 题 | 模型 {model_path}", flush=True)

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
    for arm in [a.strip() for a in args.arms.split(",") if a.strip()]:
        A_on = arm in ("A", "AB")
        B_on = arm in ("B", "AB")
        print(f"\n===== [{args.tag}] ARM {arm} (A={'on' if A_on else 'off'}, "
              f"B={'on' if B_on else 'off'}) =====", flush=True)
        t0 = time.time()
        prompts, meta = [], []
        actions = Counter()
        for it in items:
            c = ctx.get(it["qid"], {})
            chunks = [] if args.no_ctx else c.get("retrieved", [])[:args.ctx_k]
            q_terms = E.extract_terms(it["question"], lexicon)
            action, enhanced, extra = "<Original>", it["question"], []
            if A_on:
                action = X.choose_action(it["question"], q_terms)
                enhanced, extra = X.augment_query(it["question"], q_terms, chunks, action, lexicon)
                chunks = X.rerank(chunks, enhanced, lexicon)
            actions[action] += 1
            context = X.build_context(chunks)
            ref_terms = E.extract_terms(it["reference"], lexicon)
            rm = X.retrieval_metrics(chunks, ref_terms, k=3)
            rm["term_recall_at_5"] = X.retrieval_metrics(chunks, ref_terms, k=5)["term_recall_at_k"]
            if args.no_ctx:
                user = it["question"]
            else:
                user = f"【参考资料】\n{context}\n\n【问题】{it['question']}"
            if A_on:
                user = f"【查询理解】策略：{action}；规范化检索式：{enhanced}\n" + user
            prompts.append({"system": X.SYS_B if B_on else X.SYS_BASE, "user": user})
            meta.append({"qid": it["qid"], "question": it["question"],
                         "reference": it["reference"], "context": context,
                         "retr": rm, "action": action, "enhanced_query": enhanced,
                         "extra_terms": extra})
        max_new = 512 if B_on else 256
        outs = X.generate(model, tok, prompts, args.batch, max_new)
        recs = []
        for m, o in zip(meta, outs):
            rec = dict(m); rec.update(o)
            rec["rougeL_q"] = E.rouge_l(rec["reference"], rec["answer"])["f1"]
            rec["term_coverage_q"] = E.coverage(
                E.extract_terms(rec["reference"], lexicon), rec["answer"], lexicon)
            rec["halluc_q"] = len(E.hallucination_terms(
                rec["answer"], rec["reference"], lexicon, rec["context"]))
            rec["trunc_q"] = (len(E.chars(rec["answer"])) /
                              max(len(E.chars(rec["reference"])), 1)) < 0.25
            recs.append(rec)
        with open(os.path.join(OUT, f"gen_{args.tag}_{arm}.jsonl"), "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps({k: v for k, v in r.items() if k != "context"},
                                   ensure_ascii=False) + "\n")
        summ = X.summarize(recs, lexicon)
        summ["A_module"] = "on" if A_on else "off"
        summ["B_module"] = "on" if B_on else "off"
        summ["max_new_tokens"] = max_new
        summ["action_token_distribution"] = dict(actions)
        summ["wall_seconds"] = round(time.time() - t0, 1)
        summ["avg_sec_per_answer"] = round(sum(r["sec"] for r in recs) / max(len(recs), 1), 3)
        summ["peak_gpu_gb"] = round(torch.cuda.max_memory_allocated() / 1024 ** 3, 2)
        results[arm] = summ
        print(json.dumps({k: summ[k] for k in
                          ["rougeL_f1", "term_coverage", "avg_len_chars", "truncated_ratio",
                           "halluc_per_answer", "citation_rate", "refusal_rate",
                           "term_recall_at_3", "mrr", "wall_seconds"]},
                         ensure_ascii=False), flush=True)
        torch.cuda.empty_cache()

    # Win-Tie-Lose vs B0
    if "B0" in results:
        base = {r["qid"]: r for r in (
            json.loads(l) for l in open(os.path.join(OUT, f"gen_{args.tag}_B0.jsonl"), encoding="utf-8"))}
        for arm in results:
            if arm == "B0":
                continue
            w = t = l = 0
            for r in (json.loads(x) for x in open(os.path.join(OUT, f"gen_{args.tag}_{arm}.jsonl"), encoding="utf-8")):
                b = base.get(r["qid"])
                if not b: continue
                d = X.composite(r) - X.composite(b)
                if d > 0.02: w += 1
                elif d < -0.02: l += 1
                else: t += 1
            n = max(w + t + l, 1)
            results[arm]["win_tie_lose"] = {"win": w, "tie": t, "lose": l,
                                            "win_rate": round(w / n, 4)}
    meta = {"date": "2026-11-23", "tag": args.tag, "seed": args.seed,
            "n_items": len(items), "model": model_path, "no_ctx": bool(args.no_ctx),
            "ctx_k": 0 if args.no_ctx else args.ctx_k,
            "qids": [it["qid"] for it in items],
            "note": "重训模型评测，与 exp_ab_week.py 同口径同题目"}
    with open(os.path.join(OUT, f"results_{args.tag}.json"), "w", encoding="utf-8") as f:
        json.dump({"_meta": meta, "arms": results}, f, ensure_ascii=False, indent=2)
    print(f"\nsaved -> {os.path.join(OUT, f'results_{args.tag}.json')}", flush=True)


if __name__ == "__main__":
    main()
