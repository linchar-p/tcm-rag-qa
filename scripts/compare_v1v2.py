# -*- coding: utf-8 -*-
"""对比 v1（纯 BM25）vs v2（混合检索+重排）的 ft_rag 效果，生成对比图表。
输出：outputs/eval_v2/fig_v1v2_compare.png, outputs/eval_v2/v1v2_comparison.json
"""
import os, json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
matplotlib.rcParams["axes.unicode_minus"] = False

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "eval_v2")

# 加载结果
with open(os.path.join(OUT, "results_v1_backup.json"), encoding="utf-8") as f:
    v1 = json.load(f)
with open(os.path.join(OUT, "results.json"), encoding="utf-8") as f:
    v2 = json.load(f)

# v1 的 ft_rag 和 v2 的 ft_rag（可能叫 ft_rag 或 ft_rag_v2）
g1 = v1.get("ft_rag", {}).get("gen", {})
# v2 results.json 可能只有 ft_rag 一个 key
g2 = None
for k in ("ft_rag", "ft_rag_v2"):
    if k in v2:
        g2 = v2[k].get("gen", {})
        break

if g2 is None:
    print("v2 结果未找到，keys:", list(v2.keys()))
    sys.exit(1)

# 提取关键指标
metrics = [
    ("ROUGE-L F1",       g1.get("rougeL_f1", 0),     g2.get("rougeL_f1", 0)),
    ("ROUGE-1 F1",       g1.get("rouge1_f1", 0),     g2.get("rouge1_f1", 0)),
    ("术语覆盖率",        g1.get("term_coverage", 0) * 100,  g2.get("term_coverage", 0) * 100),
    ("术语召回率",        g1.get("retrieval_term_recall", 0) * 100, g2.get("retrieval_term_recall", 0) * 100),
    ("检索命中率",        g1.get("retrieval_hit_rate", 0) * 100,  g2.get("retrieval_hit_rate", 0) * 100),
    ("幻觉词/答案",       g1.get("halluc_per_answer", 0), g2.get("halluc_per_answer", 0)),
    ("截断率",           g1.get("truncated_ratio", 0) * 100, g2.get("truncated_ratio", 0) * 100),
    ("平均回答长度",       g1.get("avg_len_chars", 0), g2.get("avg_len_chars", 0)),
]

# 生成对比图
fig, axes = plt.subplots(2, 4, figsize=(16, 7))
fig.suptitle("RAG v1(纯 BM25) vs v2(混合检索+重排) — ft_rag 前后对比", fontsize=15, fontweight="bold")

for ax, (name, v1v, v2v) in zip(axes.flat, metrics):
    bars = ax.bar(["v1", "v2"], [v1v, v2v], color=["#8DAEC8", "#E8A838"], width=0.55, edgecolor="white", linewidth=1.2)
    ax.set_title(name, fontsize=11, fontweight="bold", pad=8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, max(v1v, v2v) * 1.25 if max(v1v, v2v) > 0 else 1)
    for bar, val in zip(bars, [v1v, v2v]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 1.02,
                f"{val:.1f}" if val >= 1 else f"{val:.3f}",
                ha="center", va="bottom", fontsize=10, fontweight="bold")
    # 标注变化
    diff = v2v - v1v
    if abs(diff) > 0.01:
        arrow = "↑" if diff > 0 else "↓"
        color = "#3F7D5C" if (diff > 0) == ("幻觉" not in name and "截断" not in name) else "#A23B3B"
        ax.text(0.5, 0.92, f"{arrow}{abs(diff):.1f}", transform=ax.transAxes,
                ha="center", fontsize=11, fontweight="bold", color=color)

plt.tight_layout(rect=[0, 0, 1, 0.93])
fp = os.path.join(OUT, "fig_v1v2_compare.png")
plt.savefig(fp, dpi=150, bbox_inches="tight", facecolor="white")
plt.close()
print(f"-> {fp}")

# 输出 JSON 对比表
comparison = {
    "v1_pipeline": "BM25 top-5",
    "v2_pipeline": "BM25+向量 RRF → bge-reranker-v2-m3 → reverse top-5",
    "v1": {k: round(v, 4) for k, v in [(m[0], m[1]) for m in metrics]},
    "v2": {k: round(v, 4) for k, v in [(m[0], m[2]) for m in metrics]},
    "delta": {m[0]: round(m[2] - m[1], 4) for m in metrics},
    "v2_retrieval": v2.get("ft_rag", v2.get("ft_rag_v2", {})).get("gen", {}).get("retrieval_term_recall", "N/A"),
}
jp = os.path.join(OUT, "v1v2_comparison.json")
with open(jp, "w", encoding="utf-8") as f:
    json.dump(comparison, f, ensure_ascii=False, indent=2)
print(f"-> {jp}")
print(json.dumps(comparison, ensure_ascii=False, indent=2))
