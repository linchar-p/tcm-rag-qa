# -*- coding: utf-8 -*-
"""50轮训一测一：累积QLoRA训练，每轮在4个arm上评测358题，记录最优轮次。

四arm：
  base      基座 + 无RAG   （静态，第0轮测一次后复用；不随微调变化）
  rag_only  基座 + top5RAG （静态，同上）
  ft_only   本轮adapter + 无RAG
  ft_rag    本轮adapter + top5RAG（主判优arm）

用法：
  # 冒烟（2轮 / 12题）
  python scripts/train_eval_50epoch.py --epochs 2 --limit 12 --out outputs/exp50_smoke --batch 4
  # 全量
  python scripts/train_eval_50epoch.py --epochs 50 --limit 358 --out outputs/exp50 --batch 8

断点续跑：脚本每轮把 adapter 存到 <out>/adapters/epNNN，指标追加 <out>/epoch_metrics.jsonl。
重跑同一 out 时自动从已记录的最大 epoch 继续（要求 adapters 存在）。
"""
import argparse, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import exp_ab_week as X

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
DATA = os.path.join(BASE, "data")
SYS = "你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，资料中没有的内容不要编造；引用时注明出处。"


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--epochs", type=int, default=50)
    p.add_argument("--limit", type=int, default=358)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--out", required=True)
    p.add_argument("--data", default=os.path.join(DATA, "train_rag_r2b.jsonl"))
    p.add_argument("--seed", type=int, default=20261110)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--r", type=int, default=16)
    p.add_argument("--alpha", type=int, default=32)
    p.add_argument("--max_len", type=int, default=2048)
    p.add_argument("--grad_accum", type=int, default=8)
    p.add_argument("--reuse_static", type=int, default=1, help="1=基线/仅RAG每轮复用(不随训练变)")
    p.add_argument("--start_adapter", default="", help="从指定adapter目录续训，空=新建")
    return p.parse_args()


def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def composite_score(m):
    """综合分：越高越好。沿用 exp_ab_week 的判优方向。"""
    return (m.get("term_coverage", 0) * 2
            + m.get("rougeL_f1", 0) / 100
            - m.get("truncated_ratio", 0)
            - min(m.get("halluc_per_answer", 0), 5) / 10)


def main():
    a = parse()
    os.makedirs(a.out, exist_ok=True)
    adir = os.path.join(a.out, "adapters")
    os.makedirs(adir, exist_ok=True)
    metric_path = os.path.join(a.out, "epoch_metrics.jsonl")

    import torch
    from torch.utils.data import Dataset
    from transformers import (AutoModelForCausalLM, AutoTokenizer, Trainer,
                              TrainingArguments, DataCollatorForLanguageModeling,
                              BitsAndBytesConfig)
    from peft import LoraConfig, get_peft_model, PeftModel, TaskType

    print("torch", torch.__version__, "cuda", torch.cuda.is_available(), flush=True)
    tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.bfloat16,
                             bnb_4bit_use_double_quant=True)
    base = AutoModelForCausalLM.from_pretrained(MODEL, quantization_config=bnb,
                                                device_map="auto", trust_remote_code=True)

    if a.start_adapter:
        model = PeftModel.from_pretrained(base, a.start_adapter, is_trainable=True)
        print("从adapter续训:", a.start_adapter, flush=True)
    else:
        cfg = LoraConfig(task_type=TaskType.CAUSAL_LM, r=a.r, lora_alpha=a.alpha,
                         lora_dropout=0.05,
                         target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                                         "gate_proj", "up_proj", "down_proj"], bias="none")
        model = get_peft_model(base, cfg)
    model.print_trainable_parameters()

    # ---- 评测数据（358题固定子集）----
    items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
    ctx_path = os.path.join(DATA, "rag_contexts_v2.jsonl")
    ctx = {r["qid"]: r for r in E.read_jsonl(ctx_path)}
    lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    import random
    idx = sorted(random.Random(a.seed).sample(range(len(items)), min(a.limit, len(items))))
    eval_items = [items[i] for i in idx]

    # ---- 预测组装（四arm共用同一题集与上下文）----
    prompts, metas = [], []
    for it in eval_items:
        c = ctx.get(it["qid"], {})
        chunks = c.get("retrieved", [])[:5]
        context = X.build_context(chunks)
        ref_terms = E.extract_terms(it["reference"], lex)
        rm = X.retrieval_metrics(chunks, ref_terms, k=3)
        rm["term_recall_at_5"] = X.retrieval_metrics(chunks, ref_terms, k=5)["term_recall_at_k"]
        prompts.append({
            "base": {"system": SYS, "user": it["question"]},
            "rag": {"system": SYS, "user": f"【参考资料】\n{context}\n\n【问题】{it['question']}"},
        })
        metas.append({"qid": it["qid"], "reference": it["reference"],
                      "context": context, "retr": rm})

    def run_arm(arm, use_adapter):
        pkey = "base" if arm in ("base", "ft_only") else "rag"
        plist = [{"system": p[k]["system"], "user": p[k]["user"]} for p in prompts for k in [pkey]]
        model.eval()
        model.config.use_cache = True
        t0 = time.time()
        if use_adapter:
            outs = X.generate(model, tok, plist, a.batch, 256)
        else:
            with model.disable_adapter():
                outs = X.generate(model, tok, plist, a.batch, 256)
        recs = []
        for m, o in zip(metas, outs):
            r = dict(m); r.update(o)
            r["rougeL_q"] = E.rouge_l(r["reference"], r["answer"])["f1"]
            r["term_coverage_q"] = E.coverage(E.extract_terms(r["reference"], lex), r["answer"], lex)
            r["halluc_q"] = len(E.hallucination_terms(r["answer"], r["reference"], lex, r["context"]))
            r["trunc_q"] = (len(E.chars(r["answer"])) / max(len(E.chars(r["reference"])), 1)) < 0.25
            recs.append(r)
        summ = X.summarize(recs, lex)
        summ["wall_seconds"] = round(time.time() - t0, 1)
        summ["arm"] = arm
        summ["composite"] = round(composite_score(summ), 4)
        return summ

    # ---- 静态arm（基座两格）：测一次复用 ----
    static_path = os.path.join(a.out, "static_arms.json")
    if os.path.exists(static_path):
        static = json.load(open(static_path, encoding="utf-8"))
        print("复用静态arm结果", flush=True)
    else:
        print("测定静态arm: base / rag_only ...", flush=True)
        static = {
            "base": run_arm("base", False),
            "rag_only": run_arm("rag", False),
        }
        json.dump(static, open(static_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print("静态arm完成", {k: (v["term_coverage"], v["halluc_per_answer"]) for k, v in static.items()}, flush=True)

    # ---- 断点：已完成的epoch ----
    done = set()
    if os.path.exists(metric_path):
        for l in open(metric_path, encoding="utf-8"):
            try: done.add(json.loads(l)["epoch"])
            except: pass

    # ---- 训练数据 ----
    recs = load_jsonl(a.data)
    print("训练样本", len(recs), flush=True)

    def tok_fn(rec):
        user = rec.get("instruction", "") + ("\n" + rec.get("input", "") if rec.get("input") else "")
        text = tok.apply_chat_template([
            {"role": "system", "content": SYS},
            {"role": "user", "content": user},
            {"role": "assistant", "content": rec.get("output", "")},
        ], tokenize=False, add_generation_prompt=False)
        enc = tok(text, truncation=True, max_length=a.max_len, padding="max_length")
        enc["labels"] = [-100 if t == tok.pad_token_id else t for t in enc["input_ids"]]
        return enc

    from datasets import Dataset
    ds = Dataset.from_list(recs).map(
        tok_fn, remove_columns=[k for k in recs[0].keys()])
    coll = DataCollatorForLanguageModeling(tokenizer=tok, mlm=False)
    # 显存：8GB 卡上 max_len=2048 必须开 gradient checkpointing，
    # 否则训练第一步就卡死（实测 0/200 停滞 9 分钟）。

    for ep in range(1, a.epochs + 1):
        if ep in done:
            print(f"=== epoch {ep} 已记录，跳过 ===", flush=True)
            continue
        t_ep = time.time()
        model.train()
        model.config.use_cache = False
        targs = TrainingArguments(
            output_dir=os.path.join(a.out, "hf_trainer"),
            per_device_train_batch_size=1, gradient_accumulation_steps=a.grad_accum,
            learning_rate=a.lr, num_train_epochs=1, warmup_steps=2,
            logging_steps=50, save_strategy="no", bf16=True, fp16=False,
            gradient_checkpointing=True, optim="adamw_torch", report_to="none",
            save_total_limit=1, dataloader_num_workers=0,
        )
        trainer = Trainer(model=model, args=targs, train_dataset=ds, data_collator=coll)
        tr = trainer.train()
        train_loss = round(float(tr.training_loss), 4)

        ep_adapter = os.path.join(adir, f"ep{ep:03d}")
        model.save_pretrained(ep_adapter)

        print(f"=== epoch {ep}/{a.epochs} 评测四arm ===", flush=True)
        row = {"epoch": ep, "train_loss": train_loss,
               "train_samples": len(recs), "train_seconds": round(time.time() - t_ep, 1)}
        for arm, use_ad in [("base", False), ("rag_only", False),
                            ("ft_only", True), ("ft_rag", True)]:
            if arm in static and a.reuse_static:
                row[arm] = static[arm]
            else:
                row[arm] = run_arm(arm, use_ad)
            print(f"  {arm}: cov={row[arm]['term_coverage']} rougeL={row[arm]['rougeL_f1']} "
                  f"halluc={row[arm]['halluc_per_answer']} trunc={row[arm]['truncated_ratio']} "
                  f"score={row[arm]['composite']}", flush=True)
        with open(metric_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"epoch {ep} 完成，用时 {round(time.time()-t_ep,1)}s", flush=True)

    # ---- 最优轮次 ----
    rows = [json.loads(l) for l in open(metric_path, encoding="utf-8")]
    best = max(rows, key=lambda r: r["ft_rag"]["composite"])
    json.dump({"best_epoch": best["epoch"], "best_score": best["ft_rag"]["composite"],
               "criterion": "ft_rag arm composite (cov*2 + rougeL/100 - trunc - halluc/10)",
               "n_epochs_recorded": len(rows)},
              open(os.path.join(a.out, "best_epoch.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("最优轮次", best["epoch"], "分数", best["ft_rag"]["composite"], flush=True)


if __name__ == "__main__":
    main()
