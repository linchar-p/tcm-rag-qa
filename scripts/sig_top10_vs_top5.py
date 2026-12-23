# -*- coding: utf-8 -*-
"""对检索消融 358 题端到端结果做配对 bootstrap 显著性检验（top10/top7/termfill vs top5）。

输入：outputs/exp50/retrieval_eval_top10full358.json（eval_retrieval_strategies.py 生成）
口径：配对 bootstrap B=10000，95%CI 含 0 判持平（与前几章主口径一致）。
输出：outputs/exp50/sig_top10_vs_top5.json
"""
import json
import os
import random
import statistics

import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "outputs", "exp50", "retrieval_eval_top10full358.json")
OUT = os.path.join(BASE, "outputs", "exp50", "sig_top10_vs_top5.json")
B = 10000
SEED = 20261124

METRICS = [
    ("term_coverage_q", "术语覆盖率", 1),
    ("rougeL_q", "ROUGE-L F1", 1),
    ("halluc_q", "幻觉词/答案(绝对)", -1),
    ("trunc_q", "过短截断(0/1)", -1),
]


def main():
    data = json.load(open(SRC, encoding="utf-8"))
    arm = "ft_rag"
    base_q = data["top5"][arm]["per_qid"]
    qids = sorted(base_q.keys())
    rng = np.random.default_rng(SEED)
    out = {"_meta": {"n_pairs": len(qids), "bootstrap_B": B, "seed": SEED,
                     "arm": arm, "base": "top5",
                     "src": "outputs/exp50/retrieval_eval_top10full358.json"},
           "metrics": {}}

    for strat in ("top7", "top10", "termfill", "clean"):
        cur_q = data[strat][arm]["per_qid"]
        common = [q for q in qids if q in cur_q]
        out["metrics"][strat] = {}
        for key, name, direction in METRICS:
            a = np.array([base_q[q][key] for q in common], dtype=float)
            b = np.array([cur_q[q][key] for q in common], dtype=float)
            d = b - a
            idx = rng.integers(0, len(d), size=(B, len(d)))
            boot = d[idx].mean(axis=1)
            lo, hi = np.percentile(boot, [2.5, 97.5])
            diff = float(d.mean())
            # 方向：direction=1 表示上升为变好，-1 表示下降为变好
            if lo > 0 or hi < 0:
                better = (diff > 0) if direction == 1 else (diff < 0)
                concl = "显著变好" if better else "显著变坏"
            else:
                concl = "不显著(CI含0)"
            out["metrics"][strat][key] = {
                "name": name, "direction": direction,
                "mean_top5": round(float(a.mean()), 6),
                "mean_" + strat: round(float(b.mean()), 6),
                "mean_diff": round(diff, 6),
                "ci95_low": round(float(lo), 6),
                "ci95_high": round(float(hi), 6),
                "conclusion": concl,
            }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("输出:", OUT)
    for strat, ms in out["metrics"].items():
        print("==", strat, "vs top5 ==")
        for key, m in ms.items():
            print("  %-18s diff=%+.4f CI=[%+.4f,%+.4f] %s" % (
                m["name"], m["mean_diff"], m["ci95_low"], m["ci95_high"], m["conclusion"]))


if __name__ == "__main__":
    main()
