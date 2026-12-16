# -*- coding: utf-8 -*-
"""把 QLoRA 适配器合并进 bf16 基座，产出可直接推理/部署的合并模型。
合并后推理不再有 PEFT 的逐层开销，比「4bit 基座 + 未合并 LoRA」快数倍。
"""
import os, time, shutil, torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
ADAPTER = os.path.join(BASE, "outputs", "qwen15-tcm-lora")
OUT = os.path.join(BASE, "outputs", "qwen25-tcm-lora-merged")

t0 = time.time()
print("载入 bf16 基座 (CPU) ...")
model = AutoModelForCausalLM.from_pretrained(MODEL_DIR, dtype=torch.bfloat16,
                                             device_map="cpu", trust_remote_code=True)
print("应用适配器:", ADAPTER)
model = PeftModel.from_pretrained(model, ADAPTER, device_map="cpu")
print("合并权重 ...")
model = model.merge_and_unload()
os.makedirs(OUT, exist_ok=True)
model.save_pretrained(OUT, safe_serialization=True)
tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
tok.save_pretrained(OUT)
sz = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)
         if os.path.isfile(os.path.join(OUT, f)))
print(f"已保存 -> {OUT}  ({sz/1e9:.2f} GB, 耗时 {time.time()-t0:.0f}s)")
