# -*- coding: utf-8 -*-
"""配对显著性检验：bootstrap 95% CI + Wilcoxon 符号秩（正态近似，无需 scipy）。

对同一批题目，比较两个模型（如 R2 vs R3）在逐题指标上的差异是否显著。
- 配对 bootstrap：对题目重采样 B 次，每次算均值差，取 2.5%/97.5% 分位为 95% CI。
- Wilcoxon 符号秩：把差值绝对值排序赋秩，正负号分别求和，正态近似算双尾 p 值。
- 幻觉密度 = halluc_q / 字数(答案字符数) * 1000（长度校正）。

用法：
  python scripts/significance_test.py \
      --old outputs/retrain_r2/eval_r2full/gen_r2full_B0.jsonl \
      --new outputs/retrain_r3/eval_t5/gen_r3t5_B0.jsonl \
      --out outputs/retrain_r3/significance_result.json
"""
import argparse
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = 10000
SEED = 20261124

METRICS = [
    ("rougeL_q", "ROUGE-L F1", 1),
    ("term_coverage_q", "术语覆盖率", 1),
    ("halluc_density", "幻觉密度(个/千字)", -1),
    ("halluc_q", "幻觉词/答案(绝对)", -1),
    ("trunc_q", "过短截断(0/1)", -1),
]


def read_by_qid(path):
    return {r["qid"]: r for r in E.read_jsonl(path)}


def value(rec, key):
    if key == "halluc_density":
        n = len(E.chars(rec.get("answer", "")))
        return rec["halluc_q"] / n * 1000 if n else 0.0
    if key == "trunc_q":
        return 1.0 if rec.get("trunc_q") else 0.0
    return float(rec.get(key, 0.0))


def wilcoxon(diffs):
    """正态近似双尾 p 值。diffs = new - old（已去零）。"""
    nz = np.array([d for d in diffs if abs(d) > 1e-12], dtype=float)
    n = len(nz)
    if n == 0:
        return 1.0, 0
    ranks = {}
    order = np.argsort(np.abs(nz))
    i = 0
    while i < n:
        j = i
        while j + 1 < n and abs(nz[order[j + 1]]) == abs(nz[order[i]]):
            j += 1
        avg_rank = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    w_plus = sum(ranks[k] for k in range(n) if nz[k] > 0)
    w_minus = sum(ranks[k] for k in range(n) if nz[k] < 0)
    w = min(w_plus, w_minus)
    mu = n * (n + 1) / 4.0
    sigma = math.sqrt(n * (n + 1) * (2 * n + 1) / 24.0)
    if sigma == 0:
        return 1.0, n
    z = (w - mu) / sigma
    p = math.erfc(abs(z) / math.sqrt(2))  # 双尾
    return round(p, 6), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True, help="基线逐题 jsonl（如 R2 full B0）")
    ap.add_argument("--new", required=True, help="新模型逐题 jsonl（如 R3 B0）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--label-old", default="old")
    ap.add_argument("--label-new", default="new")
    args = ap.parse_args()

    old = read_by_qid(os.path.join(BASE, args.old) if not os.path.isabs(args.old) else args.old)
    new = read_by_qid(os.path.join(BASE, args.new) if not os.path.isabs(args.new) else args.new)
    qids = sorted(set(old) & set(new))
    print(f"配对题目数: {len(qids)} (old={len(old)}, new={len(new)})")

    rng = np.random.default_rng(SEED)
    idx = np.arange(len(qids))
    result = {
        "_meta": {
            "n_pairs": len(qids), "bootstrap_B": B, "seed": SEED,
            "label_old": args.label_old, "label_new": args.label_new,
            "old_file": args.old, "new_file": args.new,
        },
        "metrics": {},
    }

    for key, name, direction in METRICS:
        ov = np.array([value(old[q], key) for q in qids], dtype=float)
        nv = np.array([value(new[q], key) for q in qids], dtype=float)
        d = nv - ov
        mean_d = float(d.mean())
        # 配对 bootstrap
        boot = np.empty(B, dtype=float)
        for b in range(B):
            s = rng.choice(idx, size=len(idx), replace=True)
            boot[b] = d[s].mean()
        lo, hi = np.percentile(boot, [2.5, 97.5])
        lo, hi = float(lo), float(hi)
        p, n_nz = wilcoxon(d)
        # 判定：CI 不含 0 且方向一致 = 显著
        if lo > 0 or hi < 0:
            sig = (lo > 0 and direction > 0) or (hi < 0 and direction < 0)
            conclusion = "显著变好" if sig else "显著变坏"
        else:
            conclusion = "不显著(CI含0)"
        result["metrics"][key] = {
            "name": name, "direction": direction,
            f"mean_{args.label_old}": round(float(ov.mean()), 6),
            f"mean_{args.label_new}": round(float(nv.mean()), 6),
            "mean_diff": round(mean_d, 6),
            "ci95_low": round(lo, 6), "ci95_high": round(hi, 6),
            "wilcoxon_p": p, "wilcoxon_n_nonzero": n_nz,
            "conclusion": conclusion,
        }
        print(f"  {name:20s} {ov.mean():.4f}→{nv.mean():.4f} "
              f"diff={mean_d:+.4f} CI[{lo:+.4f},{hi:+.4f}] p={p:.4f} {conclusion}")

    out_path = os.path.join(BASE, args.out) if not os.path.isabs(args.out) else args.out
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("saved ->", out_path)


if __name__ == "__main__":
    main()
