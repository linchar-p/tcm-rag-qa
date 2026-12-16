# -*- coding: utf-8 -*-
"""把 TCM-Instruction（conversations 格式）转换为 Alpaca 格式并追加进 train_v2.jsonl。
不重建其它数据，避免重复解析 1.9GB 语料。
"""
import os, sys, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
from build_corpus_v2 import load_tolerant_array, is_tcm

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
SRC = r"D:/中医药资料/开源补充/TCM-Instruction/TCM_text_instruction.json"
LIMIT = 8000
random.seed(42)

recs = load_tolerant_array(SRC, limit=LIMIT * 3)
print("原始条目:", len(recs))
out, seen = [], set()
for r in recs:
    convs = r.get("conversations") or []
    q = a = ""
    for c in convs:
        if c.get("role") == "user" and not q:
            q = (c.get("content") or "").strip()
        elif c.get("role") == "assistant" and not a:
            a = (c.get("content") or "").strip()
    if not q or not a:
        continue
    if q in seen:
        continue
    seen.add(q)
    if not is_tcm(q + " " + a, min_hits=1):
        continue
    out.append({"instruction": q, "input": "", "output": a})
    if len(out) >= LIMIT:
        break
print(f"中医药相关并去重后: {len(out)}")

path = os.path.join(DATA, "train_v2.jsonl")
exist = E.read_jsonl(path) if os.path.exists(path) else []
print("原 train_v2:", len(exist))
merged = exist + out
random.shuffle(merged)
with open(path, "w", encoding="utf-8") as f:
    for r in merged:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("新 train_v2:", len(merged), "->", path)

stats_path = os.path.join(DATA, "data_stats.json")
with open(stats_path, encoding="utf-8") as f:
    st = json.load(f)
st["tcm_instruction"] = len(out)
st["train_v2"] = len(merged)
with open(stats_path, "w", encoding="utf-8") as f:
    json.dump(st, f, ensure_ascii=False, indent=2)
print("data_stats.json 已更新")
