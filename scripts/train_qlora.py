# -*- coding: utf-8 -*-
"""
QLoRA / LoRA 微调脚本 —— Qwen2.5-1.5B-Instruct 中医药领域微调
用法示例:
  QLoRA(4bit): python train_qlora.py --no_quant 0
  LoRA(bf16):   python train_qlora.py --no_quant 1
"""
import argparse
import json
import os
import sys

import torch
from datasets import Dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
    DataCollatorForLanguageModeling,
    BitsAndBytesConfig,
)
from peft import LoraConfig, get_peft_model, TaskType

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
DATA_DIR = os.path.join(BASE, "data")
OUTPUT_DIR = os.path.join(BASE, "outputs", "qwen15-tcm-lora")

SYSTEM_PROMPT = "你是专业的中医药领域智能问答助手，回答应准确、严谨，必要时说明出处与注意事项。"


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--model_dir", default=MODEL_DIR)
    p.add_argument("--data", default=os.path.join(DATA_DIR, "train.jsonl"))
    p.add_argument("--output_dir", default=OUTPUT_DIR)
    p.add_argument("--no_quant", type=int, default=0, help="1=bf16 LoRA(不量化); 0=4bit QLoRA")
    p.add_argument("--r", type=int, default=16)
    p.add_argument("--alpha", type=int, default=32)
    p.add_argument("--dropout", type=float, default=0.05)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--batch", type=int, default=2)
    p.add_argument("--grad_accum", type=int, default=8)
    p.add_argument("--max_len", type=int, default=1024)
    p.add_argument("--warmup", type=float, default=0.03)
    p.add_argument("--eval_file", default="", help="留出集 jsonl，用于训练后计算 eval loss")
    p.add_argument("--eval_sample", type=int, default=200)
    p.add_argument("--save_every_epoch", type=int, default=0, help=">0 时每个 epoch 存一次 checkpoint")
    return p.parse_args()


def load_records(path):
    recs = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs


def build_messages(rec):
    user = rec.get("instruction", "")
    if rec.get("input"):
        user = user + "\n" + rec["input"]
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
        {"role": "assistant", "content": rec.get("output", "")},
    ]


def main():
    args = parse_args()
    print("torch:", torch.__version__, "cuda:", torch.cuda.is_available())
    tokenizer = AutoTokenizer.from_pretrained(args.model_dir, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    if args.no_quant:
        print("== LoRA (bf16, 不量化) ==")
        model = AutoModelForCausalLM.from_pretrained(
            args.model_dir, dtype=torch.bfloat16, device_map="auto",
            trust_remote_code=True)
    else:
        print("== QLoRA (4bit NF4) ==")
        bnb = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )
        model = AutoModelForCausalLM.from_pretrained(
            args.model_dir, quantization_config=bnb, device_map="auto",
            trust_remote_code=True)

    model.config.use_cache = False

    target_modules = ["q_proj", "k_proj", "v_proj", "o_proj",
                      "gate_proj", "up_proj", "down_proj"]
    lora_cfg = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=args.r, lora_alpha=args.alpha, lora_dropout=args.dropout,
        target_modules=target_modules, bias="none",
    )
    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()

    recs = load_records(args.data)

    def tokenize(rec):
        # 直接定长 padding，并手动把 pad 位置的 label 置为 -100，
        # 避免对填充 token 计算 loss（collator 仅做张量转换，不再 pad）。
        text = tokenizer.apply_chat_template(
            build_messages(rec), tokenize=False, add_generation_prompt=False)
        enc = tokenizer(text, truncation=True, max_length=args.max_len,
                       padding="max_length")
        pad_id = tokenizer.pad_token_id
        enc["labels"] = [-100 if t == pad_id else t for t in enc["input_ids"]]
        return enc

    ds = Dataset.from_list(recs).map(
        tokenize, remove_columns=["instruction", "input", "output"])
    collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)

    training_args = TrainingArguments(
        output_dir=args.output_dir,
        per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        num_train_epochs=args.epochs,
        warmup_steps=2,
        logging_steps=2,
        save_strategy="epoch",
        bf16=True,
        fp16=False,
        gradient_checkpointing=True,
        optim="paged_adamw_8bit" if args.no_quant == 0 else "adamw_torch",
        report_to="none",
        save_total_limit=2,
        dataloader_num_workers=0,
    )

    trainer = Trainer(
        model=model, args=training_args, train_dataset=ds,
        data_collator=collator,
    )

    print("开始训练 ...")
    trainer.train()

    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    with open(os.path.join(args.output_dir, "train_args.json"), "w", encoding="utf-8") as f:
        json.dump(vars(args), f, ensure_ascii=False, indent=2)
    print("适配器已保存到:", args.output_dir)

    # ---- 留出集评估：训练后计算 eval loss / PPL，判断是否过拟合 ----
    if args.eval_file:
        import math
        model.config.use_cache = True
        model.eval()
        recs = load_records(args.eval_file)[:args.eval_sample]
        nlls = []
        with torch.no_grad():
            for rec in recs:
                text = tokenizer.apply_chat_template(
                    build_messages(rec), tokenize=False, add_generation_prompt=False)
                enc = tokenizer(text, truncation=True, max_length=args.max_len,
                                padding="max_length", return_tensors="pt")
                labels = enc["input_ids"].clone()
                labels[labels == tokenizer.pad_token_id] = -100
                out = model(input_ids=enc["input_ids"].to(model.device),
                            labels=labels.to(model.device))
                nlls.append(float(out.loss))
        mean = sum(nlls) / max(len(nlls), 1)
        var = sum((x - mean) ** 2 for x in nlls) / max(len(nlls), 1)
        res = {"n": len(nlls), "eval_loss": round(mean, 4),
               "eval_ppl": round(math.exp(mean), 3),
               "eval_loss_std": round(math.sqrt(var), 4),
               "eval_file": args.eval_file, "train_samples": len(recs)}
        print("留出集评估:", res)
        with open(os.path.join(args.output_dir, "eval_loss.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
