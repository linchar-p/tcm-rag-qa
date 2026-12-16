# -*- coding: utf-8 -*-
"""
微调前后对比测试：对固定 eval_questions 分别用「基座模型」与「微调后模型」生成回答，
记录响应速度(tokens/s)与回答文本。运行两次(分别指定 --label base / ft)：
  python test_compare.py --label base --adapter 0
  python test_compare.py --label ft   --adapter 1
输出: outputs/answers_{label}.jsonl
"""
import argparse
import json
import os
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
DATA_DIR = os.path.join(BASE, "data")
OUTPUT_DIR = os.path.join(BASE, "outputs")
ADAPTER = os.path.join(BASE, "outputs", "qwen15-tcm-lora")

SYSTEM_PROMPT = "你是专业的中医药领域智能问答助手，回答应准确、严谨，必要时说明出处与注意事项。"


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--label", required=True, help="base / ft")
    p.add_argument("--adapter", type=int, default=0, help="1=加载微调适配器")
    p.add_argument("--max_new", type=int, default=384)
    return p.parse_args()


def main():
    args = parse_args()
    tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)

    print("loading model (adapter=%d) ..." % args.adapter)
    if args.adapter:
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                  bnb_4bit_compute_dtype=torch.bfloat16,
                                  bnb_4bit_use_double_quant=True)
        base = AutoModelForCausalLM.from_pretrained(
            MODEL_DIR, quantization_config=bnb, device_map="auto", trust_remote_code=True)
        model = PeftModel.from_pretrained(base, ADAPTER, device_map="auto")
    else:
        # 基线也用 4bit 量化，与微调后保持同一推理配置，确保速度/质量对比只差"LoRA 适配器"
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                  bnb_4bit_compute_dtype=torch.bfloat16,
                                  bnb_4bit_use_double_quant=True)
        model = AutoModelForCausalLM.from_pretrained(
            MODEL_DIR, quantization_config=bnb, device_map="auto", trust_remote_code=True)
    model.eval()

    with open(os.path.join(DATA_DIR, "eval_questions.json"), "r", encoding="utf-8") as f:
        questions = json.load(f)

    out_path = os.path.join(OUTPUT_DIR, f"answers_{args.label}.jsonl")
    results = []
    for q in questions:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": q["question"]},
        ]
        text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(text, return_tensors="pt").to(model.device)
        t0 = time.time()
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=args.max_new,
                                 do_sample=False, temperature=1.0, top_p=1.0,
                                 repetition_penalty=1.1)
        t1 = time.time()
        gen = out[0][inputs["input_ids"].shape[1]:]
        answer = tokenizer.decode(gen, skip_special_tokens=True)
        n_tok = gen.shape[0]
        tps = n_tok / max(t1 - t0, 1e-6)
        rec = {"id": q["id"], "question": q["question"], "reference": q["reference"],
               "answer": answer, "tokens": n_tok, "seconds": round(t1 - t0, 2),
               "tokens_per_sec": round(tps, 2)}
        results.append(rec)
        print(f"[{args.label}] Q{q['id']:02d} {n_tok} tok {tps:.1f} tok/s | {q['question'][:24]}")

    with open(out_path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("saved ->", out_path)


if __name__ == "__main__":
    main()
