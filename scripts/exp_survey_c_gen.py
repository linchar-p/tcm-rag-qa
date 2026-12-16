# -*- coding: utf-8 -*-
"""实验C 第二阶段：在扰动上下文上跑生成评测，测「鲁棒性四能力」
复用 run_eval_v2 的模型加载与生成逻辑，arm 名：
  cf_noise  → 噪声鲁棒（检索结果中混入 2 条「相关但无信息」文档）
  cf_cf     → 反事实鲁棒（首位插入含错误功效的伪证据）
  cf_neg    → 负向拒答（问题改为语料未覆盖的冷门细节，看是否编造）
输出：outputs/exp_survey/expC_robustness_gen.json
"""
import os, sys, time, json, argparse
import torch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "exp_survey")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import run_eval_v2 as R

ap = argparse.ArgumentParser()
ap.add_argument("--arms", default="cf_noise,cf_cf,cf_neg")
ap.add_argument("--batch", type=int, default=16)
ap.add_argument("--max_new", type=int, default=256)
args = ap.parse_args()

lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
base_recs = {r["qid"]: r for r in E.read_jsonl(os.path.join(BASE, "outputs", "eval_v2", "gen_ft_rag_512.jsonl"))}
base_arm = {r["qid"]: r for r in E.read_jsonl(os.path.join(BASE, "outputs", "eval_v2", "gen_base.jsonl"))}

CTX = {
    "cf_noise": "rag_contexts_noise.jsonl",
    "cf_cf": "rag_contexts_cf.jsonl",
    "cf_neg": "rag_contexts_neg.jsonl",
}

# 反事实集只有 157 题、负向集问题被改写，需各自对齐
ctxmaps = {a: {r["qid"]: r for r in E.read_jsonl(os.path.join(DATA, CTX[a]))} for a in CTX}

results = {}
for arm in [a.strip() for a in args.arms.split(",") if a.strip()]:
    print(f"\n===== ARM {arm} =====", flush=True)
    t0 = time.time()
    tok, model = R.load_model(use_adapter=True, no_quant=True,
                              ft_model=os.path.join(BASE, "outputs", "qwen25-tcm-lora-merged"))
    ctxs = ctxmaps[arm]
    prompts, run_items = [], []
    for qid, c in ctxs.items():
        it = dict(items[qid])
        if arm == "cf_neg":
            it["question"] = c.get("question", it["question"])
        it["context"] = c["context"]
        it["retrieved"] = c["retrieved"]
        run_items.append(it)
        prompts.append({"system": R.RAG_SYSTEM,
                        "user": f"【参考资料】\n{it['context']}\n\n【问题】{it['question']}"})
    print(f"  {len(prompts)} 题待生成", flush=True)
    outs = R.batch_generate(model, tok, prompts, args.batch, args.max_new)
    recs = []
    for it, o in zip(run_items, outs):
        recs.append({**it, **o})
    path = os.path.join(OUT, f"gen_{arm}.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---- 指标 ----
    m = {"arm": arm, "n": len(recs), "seconds": round(time.time() - t0, 1)}
    refs = [r.get("reference", "") for r in recs]
    hyps = [r["answer"] for r in recs]
    rg = E.rouge_all(refs, hyps)
    m["rougeL_f1"] = rg["rougeL_f1"]
    m["rouge1_f1"] = rg["rouge1_f1"]
    m["bleu2"] = E.bleu(refs, hyps).get("bleu2")
    # 术语覆盖率
    cov = []
    for r in recs:
        ts = E.extract_terms(r.get("reference", ""), lex)
        got = [t for t in ts if t in E.chars(r["answer"])]
        cov.append(len(got) / len(ts) if ts else 0.0)
    m["term_coverage"] = round(sum(cov) / len(cov), 4)
    m["avg_len_chars"] = round(sum(len(h) for h in hyps) / len(hyps), 1)
    # 幻觉率（复用现有口径：答案含上下文中不存在的功效术语）
    blob_all = {r["qid"]: E.chars(r.get("context", "")) for r in recs}
    halluc, with_h = [], 0
    for r in recs:
        a = E.chars(r["answer"])
        ctxc = blob_all[r["qid"]]
        bad = [e for e in E.EFFECT_TERMS if e in a and e not in ctxc]
        halluc.append(len(bad))
        if bad:
            with_h += 1
    m["halluc_per_answer"] = round(sum(halluc) / len(halluc), 4)
    m["answers_with_halluc_rate"] = round(with_h / len(recs), 4)

    # 拒答率：答案里出现"无法回答/资料未提及/未见记载"等拒答标志
    REFUSAL = ["无法回答", "未提及", "未见记载", "没有提到", "资料未", "无法确定",
               "不知道", "不详", "未提供", "未记载", "无从得知", "无法查到", "未检索到"]
    ref_cnt = sum(1 for r in recs if any(k in r["answer"] for k in REFUSAL))
    m["refusal_rate"] = round(ref_cnt / len(recs), 4)

    # 与干净 RAG 基线逐题对照（同 qid）
    if arm != "cf_neg":
        cmp_ids = [r["qid"] for r in recs if r["qid"] in base_recs]
        if cmp_ids:
            def sc(d, ids):
                rs = [d[i].get("reference", "") for i in ids]
                hs = [d[i]["answer"] for i in ids]
                return E.rouge_all(rs, hs)["rougeL_f1"]
            m["baseline_rougeL_same_ids"] = sc(base_recs, cmp_ids)
            m["rougeL_delta_vs_clean"] = round(m["rougeL_f1"] - m["baseline_rougeL_same_ids"], 4)
            m["n_compared"] = len(cmp_ids)
            # 幻觉率对照
            def hall(d, ids):
                n, w = 0, 0
                for i in ids:
                    a = E.chars(d[i]["answer"])
                    ctxc = E.chars(d[i].get("context", "") or "")
                    bad = [e for e in E.EFFECT_TERMS if e in a and e not in ctxc]
                    n += len(bad)
                    w += 1 if bad else 0
                return round(n / max(len(ids), 1), 4), round(w / max(len(ids), 1), 4)
            hb, wb = hall(base_recs, cmp_ids)
            m["baseline_halluc_per_answer"] = hb
            m["baseline_answers_with_halluc_rate"] = wb
    else:
        # 负向拒答：与基座模型对照，看加检索后拒答率是否上升
        cmp_ids = [r["qid"] for r in recs if r["qid"] in base_arm]
        if cmp_ids:
            rc = sum(1 for i in cmp_ids if any(k in base_arm[i]["answer"] for k in REFUSAL))
            m["base_model_refusal_rate_same_ids"] = round(rc / len(cmp_ids), 4)
            m["n_compared"] = len(cmp_ids)

    results[arm] = m
    print(json.dumps(m, ensure_ascii=False, indent=2), flush=True)
    del model
    torch.cuda.empty_cache()

json.dump(results, open(os.path.join(OUT, "expC_robustness_gen.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"\n-> outputs/exp_survey/expC_robustness_gen.json", flush=True)
