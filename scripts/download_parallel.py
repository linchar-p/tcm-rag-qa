# -*- coding: utf-8 -*-
"""大文件多连接分片并行下载（绕过单连接限速）。
用法: python download_parallel.py
"""
import os, subprocess, math, shutil, json
from concurrent.futures import ThreadPoolExecutor

BASE = r"D:/中医药资料/开源补充"
MIRROR = "https://hf-mirror.com/datasets"

TASKS = [
    # (repo_id, 本地子目录, 仓库内路径)
    ("FreedomIntelligence/TCM-Instruction-Tuning-ShizhenGPT",
     "TCM-Instruction", "TCM_text_instruction.json"),
    ("FreedomIntelligence/TCM-Pretrain-Data-ShizhenGPT",
     "ShizhenGPT-BookCorpus", "TCM_pretrain_book_corpus.json"),
]
N = 16  # 每文件连接数

def url_of(repo, path):
    import urllib.parse
    return f"{MIRROR}/{repo}/resolve/main/{urllib.parse.quote(path, safe='/')}"

def content_length(url):
    r = subprocess.run(["curl", "-sIL", "--max-time", "40", url],
                       capture_output=True, text=True)
    vals = [ln.split(":",1)[1].strip() for ln in r.stdout.splitlines()
            if ln.lower().startswith("content-length:")]
    return int(vals[-1]) if vals and vals[-1].isdigit() else 0

def api_size(repo, relpath):
    """从 HF tree API 取精确文件大小（含 LFS 文件）。"""
    r = subprocess.run(["curl", "-sL", "--max-time", "60",
                        f"https://hf-mirror.com/api/datasets/{repo}/tree/main?recursive=true"],
                       capture_output=True, text=True, encoding="utf-8")
    try:
        for s in json.loads(r.stdout):
            if s.get("path") == relpath and s.get("size"):
                return int(s["size"])
    except Exception:
        pass
    return 0

def grab(url, a, b, out):
    subprocess.run(["curl", "-sL", "--fail", "--retry", "5", "--retry-delay", "2",
                    "--connect-timeout", "30", "-r", f"{a}-{b}", "-o", out, url],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def download(repo, subdir, relpath):
    url = url_of(repo, relpath)
    dst = os.path.join(BASE, subdir, relpath.replace("/", os.sep))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    size = api_size(repo, relpath) or content_length(url)
    if not size:
        print(f"[SKIP] 无法获取大小: {relpath}"); return
    if os.path.exists(dst) and os.path.getsize(dst) == size:
        print(f"[SKIP] 已完整: {relpath} ({size/1e6:.1f}MB)"); return
    parts_dir = os.path.join(BASE, "_parts", os.path.basename(relpath))
    os.makedirs(parts_dir, exist_ok=True)
    n = N
    chunk = math.ceil(size / n)
    print(f"[START] {relpath}  size={size/1e6:.1f}MB  chunks={n}", flush=True)

    def job(i):
        a = i * chunk
        b = min(a + chunk - 1, size - 1)
        out = os.path.join(parts_dir, f"part_{i:03d}")
        if os.path.exists(out) and os.path.getsize(out) == (b - a + 1):
            return
        grab(url, a, b, out)

    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(job, range(n)))

    # 拼接
    with open(dst, "wb") as f:
        for i in range(n):
            p = os.path.join(parts_dir, f"part_{i:03d}")
            with open(p, "rb") as pf:
                shutil.copyfileobj(pf, f, 4*1024*1024)
    ok = os.path.getsize(dst) == size
    print(f"[{'OK' if ok else 'SIZE-MISMATCH'}] {relpath} -> {os.path.getsize(dst)/1e6:.1f}MB", flush=True)
    try:
        shutil.rmtree(parts_dir)
    except Exception as e:
        print(f"  (临时分片未清理: {e})", flush=True)

if __name__ == "__main__":
    for repo, subdir, rel in TASKS:
        print(f"\n===== {repo} / {subdir}/{rel} =====", flush=True)
        try:
            download(repo, subdir, rel)
        except Exception as e:
            print(f"[FAIL] {rel}: {type(e).__name__}: {e}", flush=True)
    print("\n===== ALL DONE =====", flush=True)
