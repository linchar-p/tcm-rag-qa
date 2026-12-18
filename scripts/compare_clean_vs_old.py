"""对比清洗版(exp50_clean)与旧版(exp50)在 120 题口径下的四项指标。

读取两个 epoch_metrics jsonl，输出逐轮 ft_rag 四项指标 + 综合分，
并标出清洗版最优轮次、与旧版 ep3 的差值。

用法：
  python scripts/compare_clean_vs_old.py
"""
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.path.join(BASE, "outputs", "exp50", "epoch_metrics_trend120.jsonl")
CLEAN = os.path.join(BASE, "outputs", "exp50_clean", "epoch_metrics_clean120.jsonl")

METRICS = [
    ("term_coverage", "覆盖率↑", 4),
    ("rougeL_f1", "ROUGE-L↑", 2),
    ("halluc_per_answer", "幻觉/答↓", 4),
    ("truncated_ratio", "截断率↓", 4),
    ("composite", "综合分↑", 4),
]


def load(path):
    if not os.path.exists(path):
        return None
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    return {r["epoch"]: r for r in rows}


def fmt(v, n):
    return ("%." + str(n) + "f") % v


def main():
    old, clean = load(OLD), load(CLEAN)
    if old is None:
        print("旧版指标文件不存在:", OLD)
        return
    if clean is None:
        print("清洗版指标文件不存在（评测未落盘）:", CLEAN)
        return

    print("=== 清洗版 exp50_clean 逐轮（120题, ft_rag）===")
    hdr = "轮次 | " + " | ".join(lbl for _, lbl, _ in METRICS)
    print(hdr)
    best_ep, best_score = None, -1
    for ep in sorted(clean):
        d = clean[ep]["ft_rag"]
        cells = [fmt(d[k], n) for k, _, n in METRICS]
        print("%4d | %s" % (ep, " | ".join(cells)))
        if d["composite"] > best_score:
            best_ep, best_score = ep, d["composite"]
    print("清洗版最优轮次: ep%d (综合分 %.4f)" % (best_ep, best_score))

    print()
    print("=== 旧版 exp50 逐轮（120题, ft_rag）===")
    print(hdr)
    old_best_ep, old_best_score = None, -1
    for ep in sorted(old):
        d = old[ep]["ft_rag"]
        cells = [fmt(d[k], n) for k, _, n in METRICS]
        print("%4d | %s" % (ep, " | ".join(cells)))
        if d["composite"] > old_best_score:
            old_best_ep, old_best_score = ep, d["composite"]
    print("旧版最优轮次: ep%d (综合分 %.4f)" % (old_best_ep, old_best_score))

    print()
    print("=== 直接对比：清洗版 ep%d vs 旧版 ep%d ===" % (best_ep, old_best_ep))
    a = clean[best_ep]["ft_rag"]
    b = old[old_best_ep]["ft_rag"]
    for k, lbl, n in METRICS:
        diff = a[k] - b[k]
        print("  %-10s 清洗 %.4f  旧版 %.4f  差 %+.4f" % (lbl, a[k], b[k], diff))

    print()
    print("=== 同轮次对比（清洗版 ep3 vs 旧版 ep3，控制轮数）===")
    if 3 in clean and 3 in old:
        a, b = clean[3]["ft_rag"], old[3]["ft_rag"]
        for k, lbl, n in METRICS:
            diff = a[k] - b[k]
            print("  %-10s 清洗 %.4f  旧版 %.4f  差 %+.4f" % (lbl, a[k], b[k], diff))
    else:
        print("  ep3 不齐，跳过")


if __name__ == "__main__":
    main()
