# -*- coding: utf-8 -*-
"""RAG 格式对齐重训（新 B 模块）—— 从干净基座训练生成器

背景：现有 merged 模型只用了 194 条纯问答（train.jsonl），推理是 RAG 格式，
      分布不匹配导致回答塌缩（64.9 字，47.5% 过短）。
方案：用 build_rag_train.py 构造的「RAG 推理格式 + 长答案」数据，从干净基座
      Qwen2.5-1.5B-Instruct 做 QLoRA 微调，让模型学会看到参考资料就写结构化长答案。
      分阶段（每 epoch）保存 checkpoint，记录 loss/PPL，便于逐阶段对比。

用法：
  python scripts/train_rag_retrain.py --data data/train_rag_r1.jsonl \
      --output_dir outputs/retrain_r1/adapter --epochs 3 --max_len 2048
"""
import argparse
import json
import math
import os
import sys
import time

import torch
from datasets import Dataset
from transformers import (
    AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments,
    DataCollatorForLanguageModeling, BitsAndBytesConfig,
)
from peft import LoraConfig, get_peft_model, TaskType

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--model_dir", default=MODEL_DIR)
    p.add_argument("--data", required=True)
    p.add_argument("--output_dir", required=True)
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--batch", type=int, default=1)
    p.add_argument("--grad_accum", type=int, default=16)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--r", type=int, default=16)
    p.add_argument("--alpha", type=int, default=32)
    p.add_argument("--dropout", type=float, default=0.05)
    p.add_argument("--max_len", type=int, default=2048)
    p.add_argument("--no_quant", type=int, default=0)
    p.add_argument("--no_gc", type=int, default=1, help="1=关闭 gradient checkpointing（提速，8GB 够用）")
    p.add_argument("--optim", default="adamw_torch", help="优化器：adamw_torch 或 paged_adamw_8bit")
    p.add_argument("--seed", type=int, default=20261123)
    return p.parse_args()


class DynamicPadCollator:
    """batch 内按实际长度动态 padding，labels 的 pad 位置置 -100。
    相比 padding='max_length' 可省 30%+ 无效计算。"""
    def __init__(self, pad_id):
        self.pad_id = pad_id

    def __call__(self, features):
        mx = max(len(f["input_ids"]) for f in features)
        ids, labels, attn = [], [], []
        for f in features:
            n = len(f["input_ids"])
            p = mx - n
            ids.append(f["input_ids"] + [self.pad_id] * p)
            labels.append(f["labels"] + [-100] * p)
            attn.append([1] * n + [0] * p)
        return {
            "input_ids": torch.tensor(ids, dtype=torch.long),
            "labels": torch.tensor(labels, dtype=torch.long),
            "attention_mask": torch.tensor(attn, dtype=torch.long),
        }


def main():
    args = parse_args()
    t0 = time.time()
    os.makedirs(args.output_dir, exist_ok=True)
    print("torch", torch.__version__, "cuda", torch.cuda.is_available(), flush=True)
    print("配置", vars(args), flush=True)

    torch.manual_seed(args.seed)
    tok = AutoTokenizer.from_pretrained(args.model_dir, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    if args.no_quant:
        model = AutoModelForCausalLM.from_pretrained(
            args.model_dir, dtype=torch.bfloat16, device_map="auto", trust_remote_code=True)
    else:
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                 bnb_4bit_compute_dtype=torch.bfloat16,
                                 bnb_4bit_use_double_quant=True)
        model = AutoModelForCausalLM.from_pretrained(
            args.model_dir, quantization_config=bnb, device_map="auto", trust_remote_code=True)
    model.config.use_cache = False

    lora = LoraConfig(
        task_type=TaskType.CAUSAL_LM, r=args.r, lora_alpha=args.alpha,
        lora_dropout=args.dropout,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
        bias="none",
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    recs = []
    with open(os.path.join(BASE, args.data) if not os.path.isabs(args.data) else args.data,
              encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    print(f"训练样本 {len(recs)} 条", flush=True)

    def tokenize(rec):
        # 构造与推理完全一致的 chat：system 固定，user=参考资料+问题（已在 instruction 内）
        msgs = [
            {"role": "system", "content": "你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，资料中没有的内容不要编造；引用时注明出处。"},
            {"role": "user", "content": rec["instruction"]},
            {"role": "assistant", "content": rec["output"]},
        ]
        text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
        # 动态 padding：此处不 padding，交给 collator 按 batch 内最长对齐
        enc = tok(text, truncation=True, max_length=args.max_len)
        ids = enc["input_ids"]
        labels = [-100 if t == tok.pad_token_id else t for t in ids]
        return {"input_ids": ids, "labels": labels}

    ds = Dataset.from_list(recs).map(
        tokenize, remove_columns=[c for c in recs[0].keys()], desc="tokenize")
    collator = DynamicPadCollator(tok.pad_token_id)

    targs = TrainingArguments(
        output_dir=args.output_dir,
        per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        num_train_epochs=args.epochs,
        warmup_steps=11,
        logging_steps=10,
        save_strategy="epoch",
        bf16=True, fp16=False,
        gradient_checkpointing=not bool(args.no_gc),
        optim=args.optim,
        report_to="none",
        save_total_limit=args.epochs + 1,
        dataloader_num_workers=0,
        seed=args.seed,
    )
    trainer = Trainer(model=model, args=targs, train_dataset=ds, data_collator=collator)

    print("开始训练 ...", flush=True)
    train_result = trainer.train()

    model.save_pretrained(args.output_dir)
    tok.save_pretrained(args.output_dir)
    with open(os.path.join(args.output_dir, "train_args.json"), "w", encoding="utf-8") as f:
        json.dump(vars(args), f, ensure_ascii=False, indent=2)

    # 记录 loss 曲线 + 各阶段评测
    hist = train_result.metrics
    log_file = os.path.join(os.path.dirname(args.output_dir), "train_history.json")
    out = {
        "data": args.data, "n_samples": len(recs), "config": vars(args),
        "train_loss": hist.get("train_loss"),
        "train_runtime_sec": round(hist.get("train_runtime", 0), 1),
        "train_samples_per_sec": hist.get("train_samples_per_second"),
        "elapsed_sec": round(time.time() - t0, 1),
        "log_history": trainer.state.log_history,
    }
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"适配器 -> {args.output_dir}", flush=True)
    print(f"训练记录 -> {log_file}", flush=True)
    print(f"train_loss={out['train_loss']}  runtime={out['train_runtime_sec']}s", flush=True)


if __name__ == "__main__":
    main()
