# -*- coding: utf-8 -*-
"""为配对显著性检验生成"逐题"结果（eval_50.py 只存汇总，无法配对）。

口径与 eval_50.py --limit 358 --seed 20261110 完全一致：同一批题、同一 prompt、
同一生成参数（batch=4, max_new=256）。区别只是把每题的 rougeL_q / term_coverage_q /
halluc_q / trunc_q / answer 落盘，供 significance_test.py 配对使用。

只跑显著性需要的 4 个 arm：base、rag_only（静态）+ ep003_ft_rag、ep010_ft_rag。

用法（在 D:\tcm-ft 根目录敲）：
  ./venv/Scripts/python.exe -u scripts/eval_detail_for_sig.py \
      --out outputs/exp50/detail --batch 4 > outputs/exp50/detail_gen.log 2>&1

产出：base.jsonl / rag_only.jsonl / ep003_ft_rag.jsonl / ep010_ft_rag.jsonl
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
    p.add_argument("--out", required=True, help="逐题结果输出目录")
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--seed", type=int, default=20261110)
    p.add_argument("--limit", type=int, default=358)
    return p.parse_args()


def main():
    a = parse()
    os.makedirs(a.out, exist_ok=True)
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
    print("逐题样本数", len(ev), flush=True)

    prompts0, metas = [], []
    for it in ev:
        c = ctx.get(it["qid"], {})
        chunks = c.get("retrieved", [])[:5]
        ctx_text = X.build_context(chunks)
        prompts0.append({
            "base": {"system": SYS, "user": it["question"]},
            "rag": {"system": SYS, "user": f"【参考资料】\n{ctx_text}\n\n【问题】{it['question']}"},
        })
        metas.append({"qid": it["qid"], "reference": it["reference"], "context": ctx_text})

    def run_arm(model, arm, use_rag, name):
        path = os.path.join(a.out, name + ".jsonl")
        if os.path.exists(path):
            n = sum(1 for _ in open(path, encoding="utf-8"))
            if n == len(ev):
                print("跳过已存在", name, n, "题", flush=True)
                return
        key = "rag" if use_rag else "base"
        plist = [p[key] for p in prompts0]
        t0 = time.time()
        outs = X.generate(model, tok, plist, a.batch, 256)
        with open(path, "w", encoding="utf-8") as f:
            for m, o in zip(metas, outs):
                r = dict(m); r.update(o)
                r["rougeL_q"] = E.rouge_l(r["reference"], r["answer"])["f1"]
                r["term_coverage_q"] = E.coverage(E.extract_terms(r["reference"], lex), r["answer"], lex)
                r["halluc_q"] = len(E.hallucination_terms(r["answer"], r["reference"], lex, r["context"]))
                r["trunc_q"] = (len(E.chars(r["answer"])) / max(len(E.chars(r["reference"])), 1)) < 0.25
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"arm {name} 完成 {len(metas)}题 {round(time.time()-t0,1)}s -> {path}", flush=True)

    # 静态 arm：纯基座
    base.config.use_cache = True
    run_arm(base, "base", False, "base")
    run_arm(base, "rag_only", True, "rag_only")

    # adapter arm：逐轮加载，生成完即释放
    adir = os.path.join(BASE, "outputs", "exp50", "adapters")
    for ep in (3, 10):
        m = PeftModel.from_pretrained(base, os.path.join(adir, f"ep{ep:03d}"))
        m.eval(); m.config.use_cache = True
        run_arm(m, "ft_rag", True, f"ep{ep:03d}_ft_rag")
        del m
        torch.cuda.empty_cache()
    print("逐题数据生成完成", flush=True)


if __name__ == "__main__":
    main()
