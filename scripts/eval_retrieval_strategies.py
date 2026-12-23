# -*- coding: utf-8 -*-
"""端到端验证：同一 ep3 adapter、同一批 120 题，只替换检索 context，比较指标。

策略（context 文件）：
  top5    : data/rag_contexts_v2.jsonl          （现状基线）
  top7    : data/rag_contexts_v2_top7.jsonl
  termfill: data/rag_contexts_v2_termfill.jsonl

评测 arm：
  rag_only（基座+RAG）与 ft_rag（ep3 adapter+RAG），因这两种才受 context 影响。
  base / ft_only 不注入参考资料，不受检索策略影响，无需重测。

无泄漏：context 文件由 build_ctx_retrieval_opt.py 生成，选块只用问题术语+rerank分数。

用法：
  python scripts/eval_retrieval_strategies.py --limit 120 --batch 4 --tag _retev120
"""
import argparse, json, os, sys, time, random
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import eval_lib as E
import exp_ab_week as X
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel
import torch

DATA = os.path.join(BASE, "data")
MODEL = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
ADAPTER = os.path.join(BASE, "outputs", "exp50", "adapters", "ep003")
SYS = "你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，资料中没有的内容不要编造；引用时注明出处。"

CTX_FILES = {
    "top5": "rag_contexts_v2.jsonl",
    "top7": "rag_contexts_v2_top7.jsonl",
    "top10": "rag_contexts_v2_top10.jsonl",
    "termfill": "rag_contexts_v2_termfill.jsonl",
    "clean": "rag_contexts_clean.jsonl",
}


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=120)
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--seed", type=int, default=20261110)
    p.add_argument("--tag", type=str, default="_retev120")
    p.add_argument("--arms", type=str, default="rag_only,ft_rag",
                   help="逗号分隔的评测arm，默认rag_only,ft_rag；仅补端到端覆盖率可设ft_rag")
    p.add_argument("--strategies", type=str, default="",
                   help="逗号分隔的context策略，默认全部；如 top5,top10")
    return p.parse_args()


def composite(m):
    return (m.get("term_coverage", 0) * 2 + m.get("rougeL_f1", 0) / 100
            - m.get("truncated_ratio", 0) - min(m.get("halluc_per_answer", 0), 5) / 10)


def load_ctx(fn):
    return {r["qid"]: r for r in E.read_jsonl(os.path.join(DATA, fn))}


def main():
    a = parse()
    items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
    lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    idx = sorted(random.Random(a.seed).sample(range(len(items)), min(a.limit, len(items))))
    ev = [items[i] for i in idx]
    ev_ids = set(it["qid"] for it in ev)
    print("评测题数:", len(ev), flush=True)

    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.bfloat16,
                             bnb_4bit_use_double_quant=True)
    base = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb,
                                                device_map="auto", trust_remote_code=True)
    tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    ft = PeftModel.from_pretrained(base, ADAPTER)
    ft.eval(); ft.config.use_cache = True
    base.eval()

    out = {}
    out_path = os.path.join(BASE, "outputs", "exp50", f"retrieval_eval{a.tag}.json")
    # 增量模式：若结果文件已存在且只跑指定策略，则保留已有策略结果
    if a.strategies and os.path.exists(out_path):
        out = json.load(open(out_path, encoding="utf-8"))
    want = [x.strip() for x in a.strategies.split(",") if x.strip()] if a.strategies else list(CTX_FILES)
    for strat, fn in CTX_FILES.items():
        if strat not in want:
            continue
        ctx = load_ctx(fn)
        prompts, metas = [], []
        for it in ev:
            c = ctx.get(it["qid"], {})
            chunks = c.get("retrieved", [])[:5] if strat == "top5" else c.get("retrieved", [])
            ctx_text = X.build_context(chunks)
            prompts.append({"system": SYS, "user": f"【参考资料】\n{ctx_text}\n\n【问题】{it['question']}"})
            # summarize() 需要 retr 字段：用参考答案术语离线评估检索召回（仅评估，不参与生成）
            rt = E.extract_terms(it["reference"], lex)
            rm = X.retrieval_metrics(chunks, rt, k=3)
            rm["term_recall_at_5"] = X.retrieval_metrics(chunks, rt, k=5)["term_recall_at_k"]
            metas.append({"qid": it["qid"], "reference": it["reference"],
                          "context": ctx_text, "n_chunks": len(chunks), "retr": rm})
        arm_res = {}
        arm_models = {"rag_only": base, "ft_rag": ft}
        for arm_name in [x.strip() for x in a.arms.split(",") if x.strip()]:
            model = arm_models[arm_name]
            t0 = time.time()
            outs = X.generate(model, tok, prompts, a.batch, 256)
            recs = []
            for m, o in zip(metas, outs):
                r = dict(m); r.update(o)
                r["rougeL_q"] = E.rouge_l(r["reference"], r["answer"])["f1"]
                r["term_coverage_q"] = E.coverage(E.extract_terms(r["reference"], lex), r["answer"], lex)
                r["halluc_q"] = len(E.hallucination_terms(r["answer"], r["reference"], lex, r["context"]))
                r["trunc_q"] = (len(E.chars(r["answer"])) / max(len(E.chars(r["reference"])), 1)) < 0.25
                recs.append(r)
            s = X.summarize(recs, lex)
            s["composite"] = round(composite(s), 4)
            s["wall_seconds"] = round(time.time() - t0, 1)
            arm_res[arm_name] = {"summary": s, "per_qid": {r["qid"]: {
                "term_coverage_q": r["term_coverage_q"], "rougeL_q": r["rougeL_q"],
                "halluc_q": r["halluc_q"], "trunc_q": r["trunc_q"],
                "answer": r["answer"], "n_chunks": r["n_chunks"]} for r in recs}}
            print("  %-9s %-9s cov=%.4f rouge=%.2f hal=%.4f score=%.4f" % (
                strat, arm_name, s["term_coverage"], s["rougeL_f1"],
                s["halluc_per_answer"], s["composite"]), flush=True)
        out[strat] = arm_res
        # 每完成一套立即落盘，防止后续长上下文批次出错导致已完成结果丢失
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print("已落盘:", out_path, flush=True)

    print("输出:", f"outputs/exp50/retrieval_eval{a.tag}.json", flush=True)


if __name__ == "__main__":
    main()
