# -*- coding: utf-8 -*-
"""模型评估主程序
三组对照：base(基座) / ft(QLoRA微调) / ft_rag(微调+BM25检索增强)
指标：留出集困惑度、生成质量(BLEU/ROUGE)、术语覆盖、幻觉率、重复率、长度、检索命中、延迟
用法:
  python run_eval.py --arms base ft --limit 2          # 冒烟
  python run_eval.py --arms base ft ft_rag --batch 8    # 全量
"""
import argparse, json, os, sys, time, re
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
ADAPTER = os.path.join(BASE, "outputs", "qwen15-tcm-lora")
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "eval")
BOOKS = r"D:/中医药资料/开源补充/zhongyi-books/books"

SYSTEM = "你是专业的中医药领域智能问答助手，回答应准确、严谨，必要时说明出处与注意事项。"
RAG_SYSTEM = "你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，资料中没有的内容不要编造；引用时注明出处。"


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--arms", default="base,ft,ft_rag")
    p.add_argument("--limit", type=int, default=0, help=">0 时只取前 N 条（冒烟测试）")
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--max_new", type=int, default=256)
    p.add_argument("--top_k", type=int, default=5)
    p.add_argument("--out", default=OUT)
    return p.parse_args()


# ---------------- 数据 ----------------
def build_prompts(limit=0):
    items = []
    with open(os.path.join(DATA, "eval_questions.json"), "r", encoding="utf-8") as f:
        for r in json.load(f):
            items.append({"qid": f"E{r['id']:02d}", "src": "eval", "question": r["question"],
                          "reference": r["reference"], "type": r.get("type", "")})
    for i, r in enumerate(E.read_jsonl(os.path.join(DATA, "test.jsonl")), 1):
        items.append({"qid": f"T{i:03d}", "src": "test", "question": r["instruction"],
                      "reference": r["output"], "type": ""})
    if limit:
        items = items[:limit]
    return items


def build_lexicon():
    recs = E.read_jsonl(os.path.join(DATA, "train.jsonl")) + E.read_jsonl(os.path.join(DATA, "test.jsonl"))
    return E.build_lexicon(recs, min_count=2)


# ---------------- 检索 ----------------
def build_rag():
    books = E.load_books(BOOKS)
    chunks = []
    for name, md in books:
        for title, body in E.split_chunks(md):
            chunks.append({"book": name, "section": title, "text": body})
    toks = [E.bm25_tokenize(c["text"]) for c in chunks]
    return chunks, E.BM25(toks)


# ---------------- 模型 ----------------
def load_model(use_adapter):
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel
    tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                              bnb_4bit_compute_dtype=torch.bfloat16,
                              bnb_4bit_use_double_quant=True)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_DIR, quantization_config=bnb, device_map="auto", trust_remote_code=True)
    if use_adapter:
        model = PeftModel.from_pretrained(model, ADAPTER, device_map="auto")
    model.eval()
    model.config.use_cache = True
    return tok, model


@torch.no_grad()
def perplexity(model, tok, records, max_len=1024):
    """在留出集上做 teacher-forcing 困惑度（只对答案部分计 loss）。"""
    nlls, details = [], []
    for r in records:
        user = r.get("instruction", "")
        if r.get("input"):
            user = user + "\n" + r["input"]
        msgs_p = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
        p_txt = tok.apply_chat_template(msgs_p, tokenize=False, add_generation_prompt=True)
        msgs_f = msgs_p + [{"role": "assistant", "content": r.get("output", "")}]
        f_txt = tok.apply_chat_template(msgs_f, tokenize=False, add_generation_prompt=False)
        p_ids = tok(p_txt, add_special_tokens=False)["input_ids"]
        f_ids = tok(f_txt, add_special_tokens=False)["input_ids"][:max_len]
        if len(f_ids) <= len(p_ids):
            continue
        labels = list(f_ids)
        for i in range(min(len(p_ids), len(labels))):
            labels[i] = -100
        ids = torch.tensor([f_ids], device=model.device)
        lab = torch.tensor([labels], device=model.device)
        out = model(input_ids=ids, labels=lab)
        n_valid = sum(1 for x in labels if x != -100)
        if n_valid == 0:
            continue
        loss = float(out.loss)
        nlls.append(loss)
        details.append({"n_tokens": n_valid, "loss": round(loss, 4)})
    if not nlls:
        return {}
    import math
    mean = sum(nlls) / len(nlls)
    return {"n_samples": len(nlls), "mean_loss": round(mean, 4),
            "perplexity": round(math.exp(mean), 3),
            "sample_loss_std": round(float(torch.tensor(nlls).std()), 4),
            "details": details}


@torch.no_grad()
def generate(model, tok, items, batch=8, max_new=256):
    """批量贪心生成。items: [{'question','context'?}]"""
    out = []
    for i in range(0, len(items), batch):
        chunk = items[i:i + batch]
        texts = []
        for it in chunk:
            if it.get("context"):
                msgs = [{"role": "system", "content": RAG_SYSTEM},
                        {"role": "user", "content": f"【参考资料】\n{it['context']}\n\n【问题】{it['question']}"}]
            else:
                msgs = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": it["question"]}]
            texts.append(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True))
        enc = tok(texts, return_tensors="pt", padding=True).to(model.device)
        t0 = time.time()
        gen = model.generate(**enc, max_new_tokens=max_new, do_sample=False,
                             temperature=1.0, top_p=1.0, repetition_penalty=1.1,
                             pad_token_id=tok.pad_token_id)
        dt = time.time() - t0
        in_len = enc["input_ids"].shape[1]
        new = gen[:, in_len:]
        ntoks = new.shape[1]
        for j, it in enumerate(chunk):
            ans = tok.decode(new[j], skip_special_tokens=True)
            n_tok = int((new[j] != tok.pad_token_id).sum())
            out.append({**it, "answer": ans, "gen_tokens": n_tok,
                        "batch_seconds": round(dt, 2),
                        "tokens_per_sec": round(n_tok * len(chunk) / max(dt, 1e-6), 2)})
        print(f"    gen {min(i+batch,len(items))}/{len(items)}  ({dt:.1f}s/batch)", flush=True)
    return out


# ---------------- 指标 ----------------
def summarize(recs, lexicon, retrieval=None):
    refs = [r["reference"] for r in recs]
    hyps = [r["answer"] for r in recs]
    m = {}
    m.update({k: v for k, v in E.bleu(refs, hyps).items() if k.startswith("bleu")})
    m.update(E.rouge_all(refs, hyps))
    cov, hal, hal_terms, rep, lratio, trunc, safety = [], [], Counter(), [], [], 0, []
    lens, toks = [], []
    for r in recs:
        ref, ans = r["reference"], r["answer"]
        terms_ref = E.extract_terms(ref, lexicon)
        cov.append(E.coverage(terms_ref, ans, lexicon))
        h = E.hallucination_terms(ans, ref, lexicon, r.get("context", ""))
        hal_terms.update(h)
        hal.append(len(h))
        rep.append(E.repetition_ratio(ans, 4))
        lens.append(len(E.chars(ans)))
        toks.append(r.get("gen_tokens", 0))
        rl = len(E.chars(ans)) / max(len(E.chars(ref)), 1)
        lratio.append(rl)
        if rl < 0.25:
            trunc += 1
        s = E.safety_marker(ans)
        safety.append(s)
    n = max(len(recs), 1)
    m.update({
        "n": len(recs),
        "avg_len_chars": round(sum(lens) / n, 1),
        "avg_gen_tokens": round(sum(toks) / n, 1),
        "len_ratio_vs_ref": round(sum(lratio) / n, 3),
        "term_coverage": round(sum(cov) / n, 4),
        "term_coverage_ge50": round(sum(1 for c in cov if c >= 0.5) / n, 3),
        "halluc_terms_per_answer": round(sum(hal) / n, 3),
        "answers_with_halluc": round(sum(1 for h in hal if h > 0) / n, 3),
        "repetition4_ratio": round(sum(rep) / n, 4),
        "truncated_ratio": round(trunc / n, 3),
        "safety_marker_rate": round(sum(1 for s in safety if s > 0) / n, 3),
        "top_halluc_terms": hal_terms.most_common(12),
    })
    if retrieval:
        m.update(retrieval)
    return m


def retrieval_metrics(items, chunks, bm25, top_k=5, lexicon=None):
    """检索层：命中率与参考答案术语召回。"""
    hit = 0
    term_recall = []
    for it in items:
        qt = E.bm25_tokenize(it["question"])
        sc = bm25.scores(qt)
        order = sorted(range(len(sc)), key=lambda i: -sc[i])[:top_k]
        picked = [chunks[i] for i in order]
        blob = "".join(c["text"] for c in picked)
        terms_ref = E.extract_terms(it["reference"], lexicon)
        if terms_ref:
            got = [t for t in terms_ref if t in blob]
            term_recall.append(len(got) / len(terms_ref))
            if got:
                hit += 1
        it["retrieved"] = [{"book": c["book"], "section": c["section"], "text": c["text"]} for c in picked]
        it["context"] = "\n\n".join(f"【{c['book']}·{c['section']}】{c['text']}" for c in picked)
    n = max(len(items), 1)
    return {"retrieval_top_k": top_k, "retrieval_hit_rate": round(hit / n, 3),
            "retrieval_term_recall": round(sum(term_recall) / n, 4) if term_recall else 0.0,
            "retrieved_chunks_total": len(chunks)}


def main():
    args = parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    os.makedirs(args.out, exist_ok=True)
    torch.cuda.reset_peak_memory_stats()

    items = build_prompts(args.limit)
    lexicon = build_lexicon()
    print(f"评测样本 {len(items)} 条 | 术语表 {len(lexicon)} 条", flush=True)

    chunks = bm25 = None
    if "ft_rag" in arms:
        chunks, bm25 = build_rag()
        print(f"RAG 索引: {len(chunks)} 块（来自 {BOOKS}）", flush=True)

    results = {}
    for arm in arms:
        print(f"\n===== ARM: {arm} =====", flush=True)
        t0 = time.time()
        tok, model = load_model(use_adapter=(arm in ("ft", "ft_rag")))
        ppl = perplexity(model, tok, E.read_jsonl(os.path.join(DATA, "test.jsonl")))
        print(f"  留出集困惑度: ppl={ppl.get('perplexity')} loss={ppl.get('mean_loss')}", flush=True)

        run_items = [dict(i) for i in items]
        retre = None
        if arm == "ft_rag":
            retre = retrieval_metrics(run_items, chunks, bm25, args.top_k, lexicon)
            print(f"  检索: hit={retre['retrieval_hit_rate']} recall={retre['retrieval_term_recall']}", flush=True)

        recs = generate(model, tok, run_items, args.batch, args.max_new)
        for r in recs:
            r["arm"] = arm
        peak = torch.cuda.max_memory_allocated() / 1024 ** 3
        summary = summarize(recs, lexicon, retre)
        summary["perplexity_test"] = ppl.get("perplexity")
        summary["mean_loss_test"] = ppl.get("mean_loss")
        summary["peak_gpu_gb"] = round(peak, 2)
        summary["wall_seconds"] = round(time.time() - t0, 1)
        results[arm] = {"summary": summary, "records": recs}

        with open(os.path.join(args.out, f"gen_{arm}.jsonl"), "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"  → {json.dumps({k: v for k, v in summary.items() if k != 'top_halluc_terms'}, ensure_ascii=False)}", flush=True)

        del model
        torch.cuda.empty_cache()

    with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("\nsaved ->", os.path.join(args.out, "results.json"))


if __name__ == "__main__":
    main()
