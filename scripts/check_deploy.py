# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/check_deploy.py
# 作用：部署前环境自检（不加载模型、不占显存），逐项检查解释器、GPU、依赖与必需资产。
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/check_deploy.py
#      加 --json outputs/deploy_check.json 可把自检结果落盘作为部署证据。
import os, sys, json, argparse, platform, importlib, socket

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REQUIRED_ASSETS = [
    ("基座模型目录", "models/Qwen2.5-1.5B-Instruct/config.json", "dir"),
    ("向量模型目录", "models/bge-base-zh-v1.5/config.json", "dir"),
    ("重排模型目录", "models/bge-reranker-v2-m3/config.json", "dir"),
    ("终版适配器", "outputs/exp50/adapters/ep003/adapter_config.json", "file"),
    ("知识库分块", "data/kb_chunks.jsonl", "file"),
    ("向量索引", "outputs/index/bge_chunks_emb.npy", "file"),
    ("分诊规则表", "data/triage_rules.json", "file"),
    ("配伍禁忌规则", "data/contra_rules.json", "file"),
    ("证候知识表", "data/syndrome_kb.json", "file"),
    ("领域术语表", "data/lexicon.json", "file"),
    ("症状别名表", "data/symptom_alias.json", "file"),
]

PACKAGES = ["torch", "transformers", "peft", "bitsandbytes", "gradio",
            "numpy", "pandas", "accelerate", "safetensors"]


def human(n):
    for u in ["B", "KB", "MB", "GB"]:
        if n < 1024 or u == "GB":
            return f"{n:.1f}{u}"
        n /= 1024.0


def dir_size(p):
    total = 0
    for root, _, files in os.walk(p):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def check_port(host, port):
    s = socket.socket()
    s.settimeout(0.5)
    busy = s.connect_ex((host, port)) == 0
    s.close()
    return busy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    ap.add_argument("--port", type=int, default=7860)
    args = ap.parse_args()

    rows = []

    def add(item, ok, detail):
        rows.append({"item": item, "status": "PASS" if ok else "FAIL", "detail": detail})
        print(f"[{'PASS' if ok else 'FAIL'}] {item}：{detail}")

    add("操作系统", True, f"{platform.system()} {platform.release()} ({platform.machine()})")
    add("Python", sys.version_info >= (3, 10),
        f"{sys.version.split()[0]}，解释器 {sys.executable}")

    try:
        import torch
        cuda_ok = torch.cuda.is_available()
        if cuda_ok:
            name = torch.cuda.get_device_name(0)
            props = torch.cuda.get_device_properties(0)
            vram = props.total_memory / 1024 ** 3
            add("GPU/CUDA", vram >= 7.0,
                f"{name}，显存 {vram:.1f}GB，torch {torch.__version__}，CUDA {torch.version.cuda}")
        else:
            add("GPU/CUDA", False, f"torch {torch.__version__} 未检测到可用 CUDA 设备")
    except Exception as e:
        add("GPU/CUDA", False, f"导入 torch 失败：{e}")

    for mod in PACKAGES:
        try:
            m = importlib.import_module(mod)
            add(f"依赖 {mod}", True, getattr(m, "__version__", "已安装"))
        except Exception as e:
            add(f"依赖 {mod}", False, f"导入失败：{e}")

    for name, rel, _ in REQUIRED_ASSETS:
        p = os.path.join(BASE, rel)
        ok = os.path.exists(p)
        if ok:
            size = dir_size(os.path.dirname(p)) if rel.endswith("config.json") else os.path.getsize(p)
            add(f"资产 {name}", True, f"{rel}（{human(size)}）")
        else:
            add(f"资产 {name}", False, f"缺少 {rel}")

    busy = check_port("127.0.0.1", args.port)
    add(f"端口 {args.port}", True,
        "已被占用（若为已启动的问答服务可直接访问）" if busy else "空闲，可启动服务")

    n_fail = sum(1 for r in rows if r["status"] == "FAIL")
    print(f"\n自检完成：{len(rows) - n_fail}/{len(rows)} 项通过")
    out = {"run_at": "2026-12-22", "python": sys.version.split()[0],
           "base": BASE, "passed": len(rows) - n_fail, "total": len(rows), "rows": rows}
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        json.dump(out, open(args.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("已写入", args.json)
    sys.exit(0 if n_fail == 0 else 1)


if __name__ == "__main__":
    main()
