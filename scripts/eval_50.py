# -*- coding: utf-8 -*-
"""阶段2：对 train_50.py 产出的每个 epoch adapter，评测四 arm，记录最优轮次。

四arm：base(基座无RAG) / rag_only(基座+RAG) / ft_only(adapter无RAG) / ft_rag(adapter+RAG)。
base 与 rag_only 不随训练变化，只测一次复用（除非 --reuse_static 0）。

用法：
  python scripts/eval_50.py --out outputs/exp50_smoke2 --limit 12 --batch 4
  python scripts/eval_50.py --out outputs/exp50 --limit 358 --batch 8 --tag _full358 > outputs/exp50/eval_full.log 2>&1
  # 10轮趋势：只评 ep1/3/5/10，120题固定子集，输出带 _trend120 后缀，不污染全量口径
  python scripts/eval_50.py --out outputs/exp50 --limit 120 --batch 4 --epoch_list 1,3,5,10 --tag _trend120 > outputs/exp50/eval_trend120.log 2>&1
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import exp_ab_week as X

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
DATA = os.path.join(BASE, "data")
SYS = "你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，资料中没有的内容不要编造；引用时注明出处。"


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--limit", type=int, default=358)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--seed", type=int, default=20261110)
    p.add_argument("--reuse_static", type=int, default=1)
    p.add_argument("--epochs", type=int, default=0, help="0=自动检测全部adapter")
    p.add_argument("--epoch_list", type=str, default="",
                   help="逗号分隔的指定轮次，如 1,3,5,10；为空则按 --epochs 规则")
    p.add_argument("--tag", type=str, default="",
                   help="输出文件后缀，区分不同题量口径，如 _trend120 / _full358")
    return p.parse_args()


def composite(m):
    return (m.get("term_coverage", 0) * 2 + m.get("rougeL_f1", 0) / 100
            - m.get("truncated_ratio", 0) - min(m.get("halluc_per_answer", 0), 5) / 10)


def main():
    a = parse()
    adir = os.path.join(a.out, "adapters")
    epochs = sorted(int(d[2:]) for d in os.listdir(adir) if d.startswith("ep") and d[2:].isdigit())
    if a.epoch_list:
        want = [int(x.strip()) for x in a.epoch_list.split(",") if x.strip()]
        missing = [e for e in want if e not in epochs]
        epochs = [e for e in want if e in epochs]
        if missing:
            print("警告：以下轮次尚无 adapter，本次跳过:", missing, flush=True)
    elif a.epochs:
        epochs = [e for e in epochs if e <= a.epochs]
    print("待评测epoch:", epochs, flush=True)

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.bfloat16,
                             bnb_4bit_use_double_quant=True)
    base = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb,
                                                device_map="auto", trust_remote_code=True)
    tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"

    items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
    ctx = {r["qid"]: r for r in E.read_jsonl(os.path.join(DATA, "rag_contexts_v2.jsonl"))}
    lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    import random
    idx = sorted(random.Random(a.seed).sample(range(len(items)), min(a.limit, len(items))))
    ev = [items[i] for i in idx]

    prompts0, metas = [], []
    for it in ev:
        c = ctx.get(it["qid"], {})
        chunks = c.get("retrieved", [])[:5]
        ctx_text = X.build_context(chunks)
        rt = E.extract_terms(it["reference"], lex)
        rm = X.retrieval_metrics(chunks, rt, k=3)
        rm["term_recall_at_5"] = X.retrieval_metrics(chunks, rt, k=5)["term_recall_at_k"]
        prompts0.append({
            "base": {"system": SYS, "user": it["question"]},
            "rag": {"system": SYS, "user": f"【参考资料】\n{ctx_text}\n\n【问题】{it['question']}"},
        })
        metas.append({"qid": it["qid"], "reference": it["reference"],
                      "context": ctx_text, "retr": rm})

    def run_arm(model, arm, use_rag):
        key = "rag" if use_rag else "base"
        plist = [p[key] for p in prompts0]
        t0 = time.time()
        outs = X.generate(model, tok, plist, a.batch, 256)
        recs = []
        for m, o in zip(metas, outs):
            r = dict(m); r.update(o)
            r["rougeL_q"] = E.rouge_l(r["reference"], r["answer"])["f1"]
            r["term_coverage_q"] = E.coverage(E.extract_terms(r["reference"], lex), r["answer"], lex)
            r["halluc_q"] = len(E.hallucination_terms(r["answer"], r["reference"], lex, r["context"]))
            r["trunc_q"] = (len(E.chars(r["answer"])) / max(len(E.chars(r["reference"])), 1)) < 0.25
            recs.append(r)
        s = X.summarize(recs, lex)
        s["wall_seconds"] = round(time.time() - t0, 1)
        s["composite"] = round(composite(s), 4)
        return s

    static_path = os.path.join(a.out, "static_arms%s.json" % a.tag)
    if a.reuse_static and os.path.exists(static_path):
        static = json.load(open(static_path, encoding="utf-8"))
    else:
        print("评测静态arm base/rag_only ...", flush=True)
        static = {"base": run_arm(base, "base", False),
                  "rag_only": run_arm(base, "rag_only", True)}
        json.dump(static, open(static_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    metric_path = os.path.join(a.out, "epoch_metrics%s.jsonl" % a.tag)
    done = set()
    if os.path.exists(metric_path):
        for l in open(metric_path, encoding="utf-8"):
            try: done.add(json.loads(l)["epoch"])
            except: pass
    train_log = {}
    tl = os.path.join(a.out, "train_log.jsonl")
    if os.path.exists(tl):
        for l in open(tl, encoding="utf-8"):
            try:
                r = json.loads(l); train_log[r["epoch"]] = r
            except: pass

    for ep in epochs:
        if ep in done:
            continue
        print(f"=== 评测 epoch {ep} ===", flush=True)
        model = PeftModel.from_pretrained(base, os.path.join(adir, f"ep{ep:03d}"))
        model.eval()
        model.config.use_cache = True
        row = {"epoch": ep}
        row.update({k: v for k, v in train_log.get(ep, {}).items()
                    if k in ("train_loss", "train_seconds", "train_samples")})
        row["base"] = static["base"]
        row["rag_only"] = static["rag_only"]
        t0 = time.time()
        row["ft_only"] = run_arm(model, "ft_only", False)
        row["ft_rag"] = run_arm(model, "ft_rag", True)
        row["eval_seconds"] = round(time.time() - t0, 1)
        # 净贡献
        for met in ("term_coverage", "rougeL_f1", "halluc_per_answer", "truncated_ratio"):
            row[f"ft_effect_{met}"] = round(row["ft_only"][met] - row["base"][met], 4)
            row[f"rag_effect_{met}"] = round(row["rag_only"][met] - row["base"][met], 4)
            row[f"both_effect_{met}"] = round(row["ft_rag"][met] - row["base"][met], 4)
        with open(metric_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"  ep{ep} ft_only score={row['ft_only']['composite']} "
              f"ft_rag score={row['ft_rag']['composite']} "
              f"cov={row['ft_rag']['term_coverage']} hal={row['ft_rag']['halluc_per_answer']}", flush=True)
        del model
        torch.cuda.empty_cache()

    rows = [json.loads(l) for l in open(metric_path, encoding="utf-8")]
    best = max(rows, key=lambda r: r["ft_rag"]["composite"])
    json.dump({"best_epoch": best["epoch"], "best_score": best["ft_rag"]["composite"],
               "criterion": "ft_rag composite = cov*2 + rougeL/100 - trunc - halluc/10",
               "n_epochs": len(rows)},
              open(os.path.join(a.out, "best_epoch%s.json" % a.tag), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("最优轮次", best["epoch"], best["ft_rag"]["composite"], flush=True)


if __name__ == "__main__":
    main()
