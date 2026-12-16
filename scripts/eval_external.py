# -*- coding: utf-8 -*-
"""外部基准验证：LingLanMiDian Hard 子集单选题准确率（零样本，不接 RAG）。

用途：检验重训是否损害通用中医知识/推理能力（灾难性遗忘检查）。
数据：D:/中医药资料/开源补充/本周新增/LingLan-Hardset/ 下 4 类各 400 题。
口径：按类别各抽 N 题，共 4N；模型只输出选项字母，正确答案字母匹配计分。
      与 LingLan 官方 LLM-judge 不可直接比数值，仅作跨模型相对趋势比较。

用法：
  python scripts/eval_external.py --model outputs/retrain_r3/merged --tag r3 --per-class 50
"""
import argparse
import json
import os
import random
import re
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LL_DIR = r"D:/中医药资料/开源补充/本周新增/LingLan-Hardset"
MCQ_SYS = "你是中医药领域专家。下面是单项选择题，请只输出选项字母（如 A），不要输出任何其他内容。"
FILES = {
    "中医考试题": "中医考试题_hardset.jsonl",
    "知识图谱": "知识图谱问答_单选_hardset.jsonl",
    "中成药": "中成药知识问答_单选_hardset.jsonl",
    "医家辨证": "医家辨证_选择题_hardset.jsonl",
}


def parse_q(rec):
    q = rec.get("题目") or rec.get("question", "")
    opts = rec.get("选项") or rec.get("options", {})
    if isinstance(opts, dict):
        opt_txt = "\n".join(f"{k}. {v}" for k, v in sorted(opts.items()))
    else:
        opt_txt = "\n".join(str(o) for o in opts)
    return f"{q}\n{opt_txt}", str(rec.get("answer", "")).strip().upper()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--per-class", type=int, default=50, help="每类抽题数（4类共 4N）")
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--seed", type=int, default=20261124)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    OUT = args.out or os.path.join(BASE, "outputs", "retrain_r3", "eval_external")
    os.makedirs(OUT, exist_ok=True)
    model_path = args.model if os.path.isabs(args.model) else os.path.join(BASE, args.model)

    rnd = random.Random(args.seed)
    tasks = []
    for name, fn in FILES.items():
        rows = [json.loads(l) for l in open(os.path.join(LL_DIR, fn), encoding="utf-8")]
        rnd.shuffle(rows)
        for r in rows[:args.per_class]:
            prompt, ans = parse_q(r)
            tasks.append({"cat": name, "id": r.get("id", ""), "prompt": prompt, "gold": ans})
    print(f"[{args.tag}] 外部验证 {len(tasks)} 题 (每类 {args.per_class}) | 模型 {model_path}", flush=True)

    tok = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(
        model_path, dtype=torch.bfloat16, device_map="auto", trust_remote_code=True).eval()
    model.config.use_cache = True

    preds = []
    with torch.no_grad():
        for i in range(0, len(tasks), args.batch):
            batch = tasks[i:i + args.batch]
            texts = [tok.apply_chat_template(
                [{"role": "system", "content": MCQ_SYS}, {"role": "user", "content": t["prompt"]}],
                tokenize=False, add_generation_prompt=True) for t in batch]
            enc = tok(texts, padding=True, truncation=True, max_length=1024, return_tensors="pt").to("cuda")
            out = model.generate(**enc, max_new_tokens=8, do_sample=False,
                                 pad_token_id=tok.pad_token_id)
            for t, o in zip(batch, out):
                gen = tok.decode(o[enc["input_ids"].shape[1]:], skip_special_tokens=True)
                m = re.search(r"[A-E]", gen.upper())
                pred = m.group(0) if m else ""
                preds.append({**t, "pred": pred, "correct": int(pred == t["gold"])})
            if (i // args.batch) % 5 == 0:
                print(f"  {min(i + args.batch, len(tasks))}/{len(tasks)}", flush=True)

    from collections import defaultdict
    by = defaultdict(list)
    for p in preds:
        by[p["cat"]].append(p["correct"])
    summary = {
        "_meta": {"model": model_path, "tag": args.tag, "per_class": args.per_class,
                  "total": len(preds), "seed": args.seed,
                  "note": "零样本单选题；与LingLan官方LLM-judge不可直接比数值，仅比跨模型趋势"},
        "overall_accuracy": round(sum(p["correct"] for p in preds) / len(preds), 4),
        "by_category": {k: round(sum(v) / len(v), 4) for k, v in by.items()},
    }
    with open(os.path.join(OUT, f"external_{args.tag}.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, f"external_{args.tag}_detail.jsonl"), "w", encoding="utf-8") as f:
        for p in preds:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("saved ->", OUT)


if __name__ == "__main__":
    main()
