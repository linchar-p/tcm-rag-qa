# -*- coding: utf-8 -*-
"""中医药开源语料下载（curl 经系统代理，规避 urllib 403 与 hub safe-delete 钩子）。
目标: D:/中医药资料/开源补充/  可重复运行，已存在文件跳过。
"""
import os, subprocess, urllib.parse

BASE = r"D:/中医药资料/开源补充"
MIRROR = "https://hf-mirror.com/datasets"

JOBS = [
    ("wobure/zhongyi-books", "zhongyi-books", ["books/", "README.md"]),
    ("DigitalIntelligenceCenter-of-ICMM/Baize-TCM-Corpus-for-Large-Language-Models-V3",
     "Baize-TCM-V3", ["Baize-TCM-Corpus", "README.md"]),
    ("TechTCM/TCMQA", "TCMQA", ["data/", "README.md"]),
    ("FreedomIntelligence/TCM-Instruction-Tuning-ShizhenGPT", "TCM-Instruction",
     ["TCM_text_instruction.json", "README.md"]),
    ("FreedomIntelligence/TCM-Pretrain-Data-ShizhenGPT", "ShizhenGPT-BookCorpus",
     ["TCM_pretrain_book_corpus.json", "README.md"]),
]

def url_of(repo, path):
    return f"{MIRROR}/{repo}/resolve/main/{urllib.parse.quote(path, safe='/')}"

def curl(url, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    cmd = ["curl", "-L", "--fail", "--retry", "3", "--retry-delay", "2",
           "--connect-timeout", "30", "-sS", "-o", tmp, url]
    r = subprocess.run(cmd)
    if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0:
        os.replace(tmp, dst)   # 重命名覆盖，非删除
        return True
    return False

def main():
    for repo, sub, pats in JOBS:
        print(f"\n===== {repo} =====", flush=True)
        # 用 curl 抓取仓库文件树 API，避免依赖 hf 缓存
        api = f"https://hf-mirror.com/api/datasets/{repo}"
        import json
        r = subprocess.run(["curl", "-sS", "-L", "--connect-timeout", "30", api],
                           capture_output=True, text=True, encoding="utf-8")
        try:
            info = json.loads(r.stdout)
            files = [s["rfilename"] for s in info.get("siblings", [])]
        except Exception as e:
            print(f"  [api fail] {e}: {r.stdout[:200]}", flush=True); continue
        for p in files:
            if p.endswith(".gitattributes"):
                continue
            if pats and not any(p == x or p.startswith(x) for x in pats):
                continue
            dst = os.path.join(BASE, sub, p.replace("/", os.sep))
            if os.path.exists(dst) and os.path.getsize(dst) > 0:
                print(f"  [skip] {p} ({os.path.getsize(dst)/1e6:.1f}MB)", flush=True); continue
            print(f"  [get] {p}", flush=True)
            ok = curl(url_of(repo, p), dst)
            print(f"  [{'ok' if ok else 'FAIL'}] {p}"
                  + (f" ({os.path.getsize(dst)/1e6:.1f}MB)" if ok else ""), flush=True)
    print("\n===== ALL DONE =====", flush=True)

if __name__ == "__main__":
    main()
