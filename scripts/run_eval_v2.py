# -*- coding: utf-8 -*-
"""v2 评估：base / ft / ft_rag 三组对照
数据：data/eval_gen.jsonl（生成质量 360 题，带参考答案）
      data/eval_mcq.jsonl（TCMQA 选择题 800 题）
      data/kb_chunks.jsonl（知识库 68,868 块，供 RAG 检索）
用法：python run_eval_v2.py --arms base ft ft_rag --batch 16
"""
import argparse, json, os, sys, time, re
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
ADAPTER = os.path.join(BASE, "outputs", "qwen15-tcm-lora")
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "eval_v2")

SYSTEM = "你是专业的中医药领域智能问答助手，回答应准确、严谨，必要时说明出处与注意事项。"
RAG_SYSTEM = ("你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，"
              "资料中没有的内容不要编造；引用时注明出处。")
MCQ_SYSTEM = "你是中医药领域专家。下面是单项选择题，请只输出选项字母（如 A），不要输出任何其他内容。"


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--arms", default="base,ft,ft_rag")
    p.add_argument("--gen_limit", type=int, default=0)
    p.add_argument("--mcq_limit", type=int, default=0)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--max_new", type=int, default=256)
    p.add_argument("--mcq_max_new", type=int, default=12)
    p.add_argument("--top_k", type=int, default=5)
    p.add_argument("--no_quant", type=int, default=1, help="1=bf16 不量化（三组统一，保证公平且快）")
    p.add_argument("--ft_model", default=os.path.join(BASE, "outputs", "qwen25-tcm-lora-merged"),
                   help="合并后的微调模型目录")
    p.add_argument("--ctx_map", default="{}", help='JSON: {"arm":"data/rag_contexts_v2.jsonl"}')
    p.add_argument("--ret_map", default="{}", help='JSON: {"arm":"outputs/eval_v2/retrieval_metrics_x.json"}')
    return p.parse_args()


def load_model(use_adapter, no_quant=False, ft_model=""):
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel
    tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    src = ft_model if (use_adapter and ft_model and os.path.isdir(ft_model)) else MODEL_DIR
    if no_quant:
        model = AutoModelForCausalLM.from_pretrained(
            src, dtype=torch.bfloat16, device_map="auto", trust_remote_code=True)
    else:
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                  bnb_4bit_compute_dtype=torch.bfloat16,
                                  bnb_4bit_use_double_quant=True)
        model = AutoModelForCausalLM.from_pretrained(
            src, quantization_config=bnb, device_map="auto", trust_remote_code=True)
        if use_adapter and src == MODEL_DIR:
            model = PeftModel.from_pretrained(model, ADAPTER, device_map="auto")
    model.eval()
    model.config.use_cache = True
    return tok, model


@torch.no_grad()
def batch_generate(model, tok, prompts, batch=16, max_new=256):
    """prompts: list[dict(system=,user=)] -> list[str]"""
    outs = []
    for i in range(0, len(prompts), batch):
        chunk = prompts[i:i + batch]
        texts = [tok.apply_chat_template(
            [{"role": "system", "content": c["system"]}, {"role": "user", "content": c["user"]}],
            tokenize=False, add_generation_prompt=True) for c in chunk]
        enc = tok(texts, return_tensors="pt", padding=True).to(model.device)
        t0 = time.time()
        gen = model.generate(**enc, max_new_tokens=max_new, do_sample=False,
                             temperature=1.0, top_p=1.0, repetition_penalty=1.1,
                             pad_token_id=tok.pad_token_id)
        dt = time.time() - t0
        new = gen[:, enc["input_ids"].shape[1]:]
        for j in range(len(chunk)):
            ans = tok.decode(new[j], skip_special_tokens=True)
            outs.append({"answer": ans,
                         "tokens": int((new[j] != tok.pad_token_id).sum()),
                         "sec": round(dt / len(chunk), 2)})
        done = min(i + batch, len(prompts))
        print(f"      {done}/{len(prompts)}  {dt:.1f}s/批  "
              f"≈{dt/max(1,(done-i)//batch):.1f}s/条", flush=True)
    return outs


@torch.no_grad()
def perplexity(model, tok, records, max_len=1024):
    nlls = []
    for r in records:
        user = r.get("instruction", "") or r.get("question", "")
        if r.get("input"):
            user += "\n" + r["input"]
        ref = r.get("output", "") or r.get("reference", "")
        mp = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
        p_txt = tok.apply_chat_template(mp, tokenize=False, add_generation_prompt=True)
        f_txt = tok.apply_chat_template(mp + [{"role": "assistant", "content": ref}],
                                        tokenize=False, add_generation_prompt=False)
        p_ids = tok(p_txt, add_special_tokens=False)["input_ids"]
        f_ids = tok(f_txt, add_special_tokens=False)["input_ids"][:max_len]
        if len(f_ids) <= len(p_ids):
            continue
        labels = list(f_ids)
        for i in range(min(len(p_ids), len(labels))):
            labels[i] = -100
        out = model(input_ids=torch.tensor([f_ids], device=model.device),
                    labels=torch.tensor([labels], device=model.device))
        nlls.append(float(out.loss))
    if not nlls:
        return {}
    import math
    mean = sum(nlls) / len(nlls)
    var = sum((x - mean) ** 2 for x in nlls) / len(nlls)
    return {"n": len(nlls), "mean_loss": round(mean, 4), "perplexity": round(math.exp(mean), 3),
            "loss_std": round(math.sqrt(var), 4)}


LETTER = re.compile(r"[（(]?\s*([A-Ea-e])\s*[）).、,，:：]?")


def extract_letter(text, choices):
    if not text:
        return None
    t = text.strip()
    m = re.search(r"(?:答案|选项|正确)\s*(?:是|为)?\s*[:：]?\s*([A-Ea-e])", t)
    if m:
        return m.group(1).upper()
    m = LETTER.match(t)
    if m:
        return m.group(1).upper()
    for ch in t[:120]:
        if ch.upper() in "ABCDE":
            return ch.upper()
    return None


def build_rag_index():
    chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
    toks = [E.bm25_tokenize(c["text"]) for c in chunks]
    return chunks, E.BM25(toks)


def retrieval_for(items, chunks, bm25, top_k, lexicon):
    hit = 0
    recalls = []
    for it in items:
        sc = bm25.scores(E.bm25_tokenize(it["question"]))
        order = sorted(range(len(sc)), key=lambda i: -sc[i])[:top_k]
        picked = [chunks[i] for i in order]
        blob = "".join(c["text"] for c in picked)
        terms = E.extract_terms(it["reference"], lexicon)
        if terms:
            got = [t for t in terms if t in blob]
            recalls.append(len(got) / len(terms))
            if got:
                hit += 1
        it["context"] = "\n\n".join(f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked)
        it["retrieved"] = [{"source": c["source"], "title": c["title"], "text": c["text"]} for c in picked]
    n = max(len(items), 1)
    return {"retrieval_top_k": top_k, "retrieval_hit_rate": round(hit / n, 3),
            "retrieval_term_recall": round(sum(recalls) / n, 4) if recalls else 0.0}


def summarize_gen(recs, lexicon):
    refs = [r["reference"] for r in recs]
    hyps = [r["answer"] for r in recs]
    m = {k: v for k, v in E.bleu(refs, hyps).items() if k.startswith("bleu")}
    m.update(E.rouge_all(refs, hyps))
    from collections import Counter
    cov, hal, hal_terms, rep, lratio, lens, toks, trunc = [], [], Counter(), [], [], [], [], 0
    safety = 0
    for r in recs:
        ref, ans = r["reference"], r["answer"]
        cov.append(E.coverage(E.extract_terms(ref, lexicon), ans, lexicon))
        h = E.hallucination_terms(ans, ref, lexicon, r.get("context", ""))
        hal_terms.update(h); hal.append(len(h))
        rep.append(E.repetition_ratio(ans, 4))
        lens.append(len(E.chars(ans))); toks.append(r.get("tokens", 0))
        rl = len(E.chars(ans)) / max(len(E.chars(ref)), 1)
        lratio.append(rl)
        if rl < 0.25:
            trunc += 1
        if E.safety_marker(ans):
            safety += 1
    n = max(len(recs), 1)
    m.update({"n": len(recs), "avg_len_chars": round(sum(lens) / n, 1),
              "avg_gen_tokens": round(sum(toks) / n, 1),
              "len_ratio_vs_ref": round(sum(lratio) / n, 3),
              "term_coverage": round(sum(cov) / n, 4),
              "cov_ge50_rate": round(sum(1 for c in cov if c >= 0.5) / n, 3),
              "halluc_per_answer": round(sum(hal) / n, 3),
              "answers_with_halluc": round(sum(1 for h in hal if h > 0) / n, 3),
              "repetition4_ratio": round(sum(rep) / n, 4),
              "truncated_ratio": round(trunc / n, 3),
              "safety_marker_rate": round(safety / n, 3),
              "top_halluc_terms": hal_terms.most_common(10)})
    return m


def main():
    args = parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    os.makedirs(OUT, exist_ok=True)
    torch.cuda.reset_peak_memory_stats()

    gen_items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
    mcq_items = E.read_jsonl(os.path.join(DATA, "eval_mcq.jsonl"))
    lexicon = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    if args.gen_limit:
        gen_items = gen_items[:args.gen_limit]
    if args.mcq_limit:
        mcq_items = mcq_items[:args.mcq_limit]
    print(f"生成评测 {len(gen_items)} 题 | 选择题 {len(mcq_items)} 题 | 术语表 {len(lexicon)}", flush=True)

    chunks = bm25 = None
    rag_ctx = {}
    ctx_map = json.loads(args.ctx_map); ret_map = json.loads(args.ret_map)
    if any(a.startswith("ft_rag") for a in arms):
        cpath = os.path.join(DATA, "rag_contexts.jsonl")
        if not os.path.exists(cpath):
            print("缺少 data/rag_contexts.jsonl，请先运行 scripts/prepare_rag.py", flush=True)
            sys.exit(1)
        _all = {}
        for cp in set([cpath] + [os.path.join(BASE, v) for v in ctx_map.values()]):
            for r in E.read_jsonl(cp):
                _all.setdefault(os.path.basename(cp), {})[r["qid"]] = r
        rag_ctx_files = {os.path.basename(cpath): _all[os.path.basename(cpath)]}
        for v in ctx_map.values():
            rag_ctx_files[os.path.basename(v)] = _all[os.path.basename(v)]
        print(f"RAG 上下文已载入 {len(rag_ctx)} 题（索引不在本进程内，节省内存）", flush=True)

    # 困惑度语料：原有测试集 + 白泽留出
    ppl_records = E.read_jsonl(os.path.join(DATA, "test.jsonl"))[:40] + \
        [{"instruction": g["question"], "input": "", "output": g["reference"]}
         for g in gen_items if g["src"] == "baize_holdout"][:200]

    results = {}
    for arm in arms:
        print(f"\n===== ARM {arm} =====", flush=True)
        t0 = time.time()
        tok, model = load_model(use_adapter=(arm in ("ft", "ft_rag")),
                                no_quant=bool(args.no_quant), ft_model=args.ft_model)

        ppl = perplexity(model, tok, ppl_records)
        print(f"  困惑度 ppl={ppl.get('perplexity')} loss={ppl.get('mean_loss')} "
              f"±{ppl.get('loss_std')} (n={ppl.get('n')})", flush=True)

        run_items = [dict(i) for i in gen_items]
        retre = None
        if arm.startswith("ft_rag"):
            _f = rag_ctx_files[os.path.basename(ctx_map.get(arm, os.path.join(DATA, "rag_contexts.jsonl")))]
            for it in run_items:
                c = _f.get(it["qid"])
                if c:
                    it["context"] = c["context"]
                    it["retrieved"] = c["retrieved"]
            rp = os.path.join(BASE, ret_map.get(arm, os.path.join(OUT, "retrieval_metrics.json")))
            if os.path.exists(rp):
                with open(rp, encoding="utf-8") as f:
                    retre = json.load(f)
            print(f"  检索 hit={retre.get('retrieval_hit_rate')} "
                  f"recall={retre.get('retrieval_term_recall')}", flush=True)

        prompts = []
        for it in run_items:
            if it.get("context"):
                prompts.append({"system": RAG_SYSTEM,
                                "user": f"【参考资料】\n{it['context']}\n\n【问题】{it['question']}"})
            else:
                prompts.append({"system": SYSTEM, "user": it["question"]})
        print("  [生成评测]", flush=True)
        outs = batch_generate(model, tok, prompts, args.batch, args.max_new)
        gen_recs = []
        for it, o in zip(run_items, outs):
            gen_recs.append({**it, **o})
        with open(os.path.join(OUT, f"gen_{arm}.jsonl"), "w", encoding="utf-8") as f:
            for r in gen_recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        gsum = summarize_gen(gen_recs, lexicon)
        if retre:
            gsum.update(retre)

        print("  [选择题评测]", flush=True)
        mp = []
        for q in mcq_items:
            ch = q["choices"]
            lines = [f"【问题】{q['question']}"]
            for i, c in enumerate(ch):
                lines.append(f"{chr(65+i)}. {c}")
            mp.append({"system": MCQ_SYSTEM, "user": "\n".join(lines)})
        mouts = batch_generate(model, tok, mp, args.batch, args.mcq_max_new)
        correct = 0
        mcq_recs = []
        for q, o in zip(mcq_items, mouts):
            pred = extract_letter(o["answer"], q["choices"])
            gold = [str(a).strip().upper()[:1] for a in q["answer"]]
            ok = pred in gold
            correct += ok
            mcq_recs.append({**{k: v for k, v in q.items() if k != "choices"},
                             "choices": q["choices"], "pred": pred, "gold": gold, "correct": bool(ok),
                             "raw": o["answer"][:80]})
        with open(os.path.join(OUT, f"mcq_{arm}.jsonl"), "w", encoding="utf-8") as f:
            for r in mcq_recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        acc = round(correct / max(len(mcq_items), 1), 4)
        print(f"  TCMQA 准确率 {acc} ({correct}/{len(mcq_items)})", flush=True)

        peak = round(torch.cuda.max_memory_allocated() / 1024 ** 3, 2)
        results[arm] = {"gen": gsum, "mcq_accuracy": acc, "mcq_n": len(mcq_items),
                        "perplexity": ppl, "peak_gpu_gb": peak,
                        "wall_seconds": round(time.time() - t0, 1)}
        print(f"  显存峰值 {peak} GB | 用时 {results[arm]['wall_seconds']}s", flush=True)
        del model
        torch.cuda.empty_cache()

    with open(os.path.join(OUT, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("\nsaved ->", os.path.join(OUT, "results.json"))


if __name__ == "__main__":
    main()
