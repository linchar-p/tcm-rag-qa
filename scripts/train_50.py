# -*- coding: utf-8 -*-
"""阶段1：累积QLoRA训练50轮，每轮保存adapter快照。不做任何评测（评测交给 eval_50.py）。

之所以训练与评测分离：实测把 generate 与 Trainer 放同一进程，
disable_adapter() 反复切换会让训练从 2.3s/step 退化到 30s/step（卡死）。
历史 train_rag_retrain.py 单进程纯训练可稳定 2.3s/step。

用法：
  python scripts/train_50.py --epochs 2 --out outputs/exp50_smoke   # 冒烟
  python scripts/train_50.py --epochs 50 --out outputs/exp50 > outputs/exp50/train.log 2>&1
断点续跑：重跑同一 --out 自动从最大 epNNN 的下一轮继续（累积adapter）。
"""
import argparse, json, os, time, sys
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
SYS = "你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，资料中没有的内容不要编造；引用时注明出处。"


def parse():
    p = argparse.ArgumentParser()
    p.add_argument("--epochs", type=int, default=50)
    p.add_argument("--out", required=True)
    p.add_argument("--data", default=os.path.join(BASE, "data", "train_rag_r2b.jsonl"))
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--r", type=int, default=16)
    p.add_argument("--alpha", type=int, default=32)
    p.add_argument("--max_len", type=int, default=2048)
    p.add_argument("--batch", type=int, default=1)
    p.add_argument("--grad_accum", type=int, default=8)
    p.add_argument("--warmup_ratio", type=float, default=0.03)
    return p.parse_args()


def main():
    a = parse()
    os.makedirs(a.out, exist_ok=True)
    adir = os.path.join(a.out, "adapters")
    os.makedirs(adir, exist_ok=True)

    import torch
    from datasets import Dataset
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
    base.config.use_cache = False

    # 找最新已完成 epoch（累积续训）
    done = sorted(int(d[2:]) for d in os.listdir(adir) if d.startswith("ep") and d[2:].isdigit())
    start = done[-1] if done else 0
    if start:
        model = PeftModel.from_pretrained(base, os.path.join(adir, f"ep{start:03d}"),
                                          is_trainable=True)
        print("从 ep", start, "续训", flush=True)
    else:
        cfg = LoraConfig(task_type=TaskType.CAUSAL_LM, r=a.r, lora_alpha=a.alpha,
                         lora_dropout=0.05,
                         target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                                         "gate_proj", "up_proj", "down_proj"], bias="none")
        model = get_peft_model(base, cfg)
    model.print_trainable_parameters()

    recs = [json.loads(l) for l in open(a.data, encoding="utf-8") if l.strip()]
    print("训练样本", len(recs), flush=True)

    def tok_fn(rec):
        user = rec.get("instruction", "") + ("\n" + rec.get("input", "") if rec.get("input") else "")
        text = tok.apply_chat_template([
            {"role": "system", "content": SYS},
            {"role": "user", "content": user},
            {"role": "assistant", "content": rec.get("output", "")},
        ], tokenize=False, add_generation_prompt=False)
        # 动态 padding：此处不 pad，交给 collator 按 batch 内最长对齐。
        # 若用 padding="max_length"(2048)，每条都填到 2048，慢几十倍并卡死。
        enc = tok(text, truncation=True, max_length=a.max_len)
        ids = enc["input_ids"]
        return {"input_ids": ids,
                "labels": [-100 if t == tok.pad_token_id else t for t in ids]}

    class DynamicPadCollator:
        def __init__(self, pad_id): self.pad_id = pad_id
        def __call__(self, features):
            mx = max(len(f["input_ids"]) for f in features)
            ids, labels, attn = [], [], []
            for f in features:
                n = len(f["input_ids"]); p = mx - n
                ids.append(f["input_ids"] + [self.pad_id] * p)
                labels.append(f["labels"] + [-100] * p)
                attn.append([1] * n + [0] * p)
            return {"input_ids": torch.tensor(ids), "labels": torch.tensor(labels),
                    "attention_mask": torch.tensor(attn)}

    ds = Dataset.from_list(recs).map(tok_fn, remove_columns=list(recs[0].keys()))
    coll = DynamicPadCollator(tok.pad_token_id)

    log = []
    for ep in range(start + 1, a.epochs + 1):
        t0 = time.time()
        targs = TrainingArguments(
            output_dir=os.path.join(a.out, "hf_trainer"),
            per_device_train_batch_size=a.batch,
            gradient_accumulation_steps=a.grad_accum,
            learning_rate=a.lr, num_train_epochs=1,
            warmup_steps=2 if ep == 1 else 0,
            logging_steps=50, save_strategy="no", bf16=True, fp16=False,
            gradient_checkpointing=True, optim="adamw_torch", report_to="none",
            save_total_limit=1, dataloader_num_workers=0,
        )
        trainer = Trainer(model=model, args=targs, train_dataset=ds, data_collator=coll)
        tr = trainer.train()
        loss = round(float(tr.training_loss), 4)
        sec = round(time.time() - t0, 1)
        ep_dir = os.path.join(adir, f"ep{ep:03d}")
        model.save_pretrained(ep_dir)
        row = {"epoch": ep, "train_loss": loss, "train_seconds": sec,
               "train_samples": len(recs), "cumulative": True,
               "data": a.data, "lr": a.lr, "r": a.r, "alpha": a.alpha,
               "max_len": a.max_len, "grad_accum": a.grad_accum}
        log.append(row)
        with open(os.path.join(a.out, "train_log.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"epoch {ep}/{a.epochs} loss={loss} {sec}s -> {ep_dir}", flush=True)
    print("训练完成，共", a.epochs, "轮", flush=True)


if __name__ == "__main__":
    main()
