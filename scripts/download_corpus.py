# -*- coding: utf-8 -*-
"""中医药开源语料下载脚本（走 hf-mirror 镜像，中国网络可用）
目标目录: D:/中医药资料/开源补充/
可重复运行（已下载文件会跳过）。
"""
import os, sys
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
from huggingface_hub import snapshot_download

BASE = r"D:/中医药资料/开源补充"

JOBS = [
    # (repo_id, local_subdir, allow_patterns)
    ("wobure/zhongyi-books", "zhongyi-books",
     ["books/*", "README.md"]),
    ("DigitalIntelligenceCenter-of-ICMM/Baize-TCM-Corpus-for-Large-Language-Models-V3",
     "Baize-TCM-V3", None),
    ("TechTCM/TCMQA", "TCMQA", None),
    ("FreedomIntelligence/TCM-Instruction-Tuning-ShizhenGPT", "TCM-Instruction",
     ["TCM_text_instruction.json", "README.md"]),
    ("FreedomIntelligence/TCM-Pretrain-Data-ShizhenGPT", "ShizhenGPT-BookCorpus",
     ["TCM_pretrain_book_corpus.json", "README.md"]),
]

def main():
    os.makedirs(BASE, exist_ok=True)
    for repo, sub, pats in JOBS:
        dst = os.path.join(BASE, sub)
        os.makedirs(dst, exist_ok=True)
        print(f"\n===== DOWNLOAD {repo} -> {dst} =====", flush=True)
        try:
            p = snapshot_download(
                repo_id=repo, repo_type="dataset", local_dir=dst,
                allow_patterns=pats, max_workers=4,
            )
            print(f"[OK] {repo} -> {p}", flush=True)
        except Exception as e:
            print(f"[FAIL] {repo}: {type(e).__name__}: {e}", flush=True)
    print("\n===== ALL DONE =====", flush=True)

if __name__ == "__main__":
    main()
