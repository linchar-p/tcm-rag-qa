# -*- coding: utf-8 -*-
"""下载 embedding / reranker 模型（16 连接并行，模型仓库用 /models/ 前缀）"""
import os, subprocess, math, json, time
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIRROR = "https://hf-mirror.com"
TARGETS = [("BAAI/bge-base-zh-v1.5", "models/bge-base-zh-v1.5"),
           ("BAAI/bge-reranker-v2-m3", "models/bge-reranker-v2-m3")]
N = 16

def api_files(repo):
    """tree API 能拿到真实文件清单（含权重），失败时重试。"""
    for _ in range(4):
        r = subprocess.run(["curl", "-sL", "--max-time", "60",
                            f"https://hf-mirror.com/api/models/{repo}/tree/main?recursive=true"],
                           capture_output=True, text=True, encoding="utf-8")
        try:
            d = json.loads(r.stdout)
            if isinstance(d, list):
                return [(x["path"], x.get("size") or 0) for x in d if x.get("type") == "file"]
        except Exception:
            pass
        time.sleep(2)
    print("api fail:", repo); return []

def dl(url, dst):
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return True
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".part"
    r = subprocess.run(["curl", "-sL", "--fail", "--retry", "5", "--retry-delay", "2",
                        "--connect-timeout", "30", "-o", tmp, url])
    if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 0:
        os.replace(tmp, dst); return True
    return False

for repo, sub in TARGETS:
    out = os.path.join(BASE, sub)
    files = api_files(repo)
    want = [(f, s) for f, s in files if f.endswith((".safetensors", ".bin", ".json", ".txt", ".model"))
            and "onnx" not in f and "openvino" not in f and "colbert" not in f
            and "sparse" not in f and "imgs" not in f and "colbert_linear" not in f and "1_Pooling" not in f and not f.endswith(".md")
            and "assets/" not in f and f != ".gitattributes"]
    print(f"\n=== {repo} -> {out} : {len(want)} 个文件 ===", flush=True)
    total = sum(s for _, s in want)
    print(f"    合计约 {total/1e6:.0f} MB；文件: {[f for f,_ in want]}", flush=True)
    def job(fs):
        f, s = fs
        url = f"{MIRROR}/{repo}/resolve/main/{f}"
        dst = os.path.join(out, f.replace("/", os.sep))
        ok = dl(url, dst)
        print(f"    [{'ok' if ok else 'FAIL'}] {f}", flush=True)
        return ok
    with ThreadPoolExecutor(max_workers=N) as ex:
        list(ex.map(job, want))
    sz = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(out) for f in fs)
    print(f"    完成 {sz/1e6:.0f} MB", flush=True)
print("\nALL DONE")
