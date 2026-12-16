# -*- coding: utf-8 -*-
"""三方对比：旧模型(塌缩基线) / R1重训(低依据数据) / R2重训(高依据数据)。
在两种 context 口径下分别对比：top5(比历史) + top10(看忠实度天花板提升)。
输出精简表，便于写实验记录。
"""
import json, os, argparse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 关键指标: key -> (中文, 方向 1高好 -1低好 0中性)
KEY = [
    ("rougeL_f1", "ROUGE-L", 1),
    ("term_coverage", "术语覆盖", 1),
    ("truncated_ratio", "截断率", -1),
    ("halluc_density", "幻觉密度/千字", -1),
    ("faithfulness_proxy", "忠实度", 1),
    ("context_utilization", "上下文利用", 1),
    ("avg_len_chars", "平均长度", 0),
    ("citation_rate", "出处率", 1),
]
CORE = ["rougeL_f1", "term_coverage", "truncated_ratio", "faithfulness_proxy"]


def load(rel):
    p = os.path.join(BASE, rel)
    if not os.path.exists(p):
        return None
    return json.load(open(p, encoding="utf-8"))["arms"]


def add_density(arms):
    for a, r in arms.items():
        h, L = r.get("halluc_per_answer"), r.get("avg_len_chars")
        r["halluc_density"] = h / L * 1000 if h is not None and L else 0.0
    return arms


def show(title, armsets):
    print("\n" + "=" * 92)
    print(title)
    print("=" * 92)
    names = list(armsets.keys())
    hdr = "%-16s" % "指标" + "".join("%14s" % n for n in names)
    print(hdr)
    print("-" * 92)
    for key, label, direction in KEY:
        row = "%-16s" % label
        for n in names:
            v = armsets[n].get("B0", {}).get(key)
            row += "%14s" % ("%.3f" % v if isinstance(v, (int, float)) else "-")
        print(row)
    # WinRate (各 arm vs 自身B0)
    print("-" * 92)
    row = "%-16s" % "WinRate(A/B/AB)"
    for n in names:
        wr = []
        for arm in ["A", "B", "AB"]:
            w = armsets[n].get(arm, {}).get("win_tie_lose")
            wr.append("%.0f%%" % (100 * w["win_rate"]) if w else "-")
        row += "%14s" % "/".join(wr)
    print(row)


def main():
    old = add_density(load("outputs/exp_ab_week/results.json"))
    r1 = add_density(load("outputs/retrain_r1/eval/results_r1.json"))
    r2_t5 = add_density(load("outputs/retrain_r2/eval_t5/results_r2t5.json"))
    r2_t10 = add_density(load("outputs/retrain_r2/eval_t10/results_r2t10.json"))
    sets = {"旧(塌缩)": old, "R1(低依据)": r1}
    if r2_t5: sets["R2(top5)"] = r2_t5
    show("B0 主对比（各模型无A无B，直接比生成器本身）", sets)
    if r2_t10:
        show("R2 双口径（同一 R2 模型，top5 vs top10 context）",
             {"R2(top5)": r2_t5, "R2(top10)": r2_t10} if r2_t5 else {"R2(top10)": r2_t10})
        # 忠实度天花板对照
        print("\n注: top10 context 的参考术语覆盖 0.536（top5 为 0.464）→ 忠实度天花板提升")


if __name__ == "__main__":
    main()
