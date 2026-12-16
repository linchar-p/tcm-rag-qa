# -*- coding: utf-8 -*-
"""补充实验：ft_rag v2 检索 + max_new_tokens=512（解决截断问题）
用法：python run_eval_512.py
"""
import os, sys, subprocess
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(BASE, "venv", "Scripts", "python.exe")
os.environ["HF_HOME"] = os.path.join(BASE, ".hf_cache")
os.environ["TORCH_HOME"] = os.path.join(BASE, ".torch_cache")
cmd = [PY, os.path.join(BASE, "scripts", "run_eval_v2.py"),
       "--arms", "ft_rag_512",
       "--ctx_map", '{"ft_rag_512":"data/rag_contexts_v2.jsonl"}',
       "--ret_map", '{"ft_rag_512":"outputs/eval_v2/retrieval_metrics_ft_rag_v2.json"}',
       "--batch", "16", "--max_new", "512"]
print("CMD:", " ".join(cmd))
subprocess.run(cmd, cwd=BASE)
