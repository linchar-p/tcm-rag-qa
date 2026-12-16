# -*- coding: utf-8 -*-
"""Convert data/train_v2.jsonl to LLaMA Factory alpaca format with system prompt.

Run from project root:
    ./venv/Scripts/python.exe scripts/make_lf_dataset.py

Output (36 MB, git-ignored): configs/llama_factory/tcm_train_v2.jsonl
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "train_v2.jsonl"
DST = ROOT / "configs" / "llama_factory" / "tcm_train_v2.jsonl"
SYSTEM = "你是专业的中医药领域智能问答助手，回答应准确、严谨，必要时说明出处与注意事项。"

n = 0
with SRC.open(encoding="utf-8") as fin, DST.open("w", encoding="utf-8") as fout:
    for line in fin:
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        out = {
            "instruction": rec.get("instruction", ""),
            "input": rec.get("input", ""),
            "output": rec.get("output", ""),
            "system": SYSTEM,
        }
        fout.write(json.dumps(out, ensure_ascii=False) + "\n")
        n += 1

print("wrote", n, "records to", DST.relative_to(ROOT), "|", DST.stat().st_size, "bytes")
