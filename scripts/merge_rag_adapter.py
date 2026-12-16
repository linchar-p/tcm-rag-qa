# -*- coding: utf-8 -*-
"""把重训得到的 LoRA 适配器合并进 bf16 基座，产出可直接推理的模型。"""
import argparse
import os
import time
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    adapter = args.adapter if os.path.isabs(args.adapter) else os.path.join(BASE, args.adapter)
    out = args.out if os.path.isabs(args.out) else os.path.join(BASE, args.out)

    t0 = time.time()
    print("载入 bf16 基座 (CPU) ...", flush=True)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_DIR, dtype=torch.bfloat16, device_map="cpu", trust_remote_code=True)
    print("应用适配器:", adapter, flush=True)
    model = PeftModel.from_pretrained(model, adapter, device_map="cpu")
    print("合并权重 ...", flush=True)
    model = model.merge_and_unload()
    os.makedirs(out, exist_ok=True)
    model.save_pretrained(out, safe_serialization=True)
    tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
    tok.save_pretrained(out)
    sz = sum(os.path.getsize(os.path.join(out, f)) for f in os.listdir(out)
             if os.path.isfile(os.path.join(out, f)))
    print(f"已保存 -> {out} ({sz/1e9:.2f} GB, 耗时 {time.time()-t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
