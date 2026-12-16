# -*- coding: utf-8 -*-
"""三方对比图：旧模型(塌缩) / R1重训 / R2重训，关键指标柱状对比。
数据源：旧 results.json / R1 results_r1.json / R2 results_r2t5.json
输出：outputs/retrain_r2/fig_3way_compare.png
"""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
paths = {
    "旧模型\n(塌缩)": "outputs/exp_ab_week/results.json",
    "R1重训\n(低依据)": "outputs/retrain_r1/eval/results_r1.json",
    "R2重训\n(高依据)": "outputs/retrain_r2/eval_t5/results_r2t5.json",
}
data = {}
for name, p in paths.items():
    d = json.load(open(os.path.join(BASE, p), encoding="utf-8"))
    data[name] = d["arms"]["B0"]

# (key, 标题, 是否百分比显示, 方向标注)
PANELS = [
    ("rougeL_f1", "ROUGE-L ↑", False),
    ("term_coverage", "术语覆盖率 ↑", True),
    ("truncated_ratio", "过短截断率 ↓", True),
    ("halluc_per_answer", "幻觉词/答案 ↓", False),
    ("faithfulness_proxy", "忠实度 ↑", True),
    ("context_utilization", "上下文利用率 ↑", True),
]

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
fig, axes = plt.subplots(2, 3, figsize=(13, 7.5))
names = list(paths.keys())
colors = ["#95a5a6", "#e67e22", "#27ae60"]
x = np.arange(len(names))

for ax, (key, title, pct) in zip(axes.flat, PANELS):
    vals = [data[n][key] for n in names]
    bars = ax.bar(x, vals, color=colors, width=0.62)
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=8)
    # 数值标签
    vmax = max(vals) if vals else 1
    dec = 3 if vmax < 1 else 2
    for b, v in zip(bars, vals):
        lab = f"{v*100:.1f}%" if pct else f"{v:.{dec}f}"
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), lab,
                ha="center", va="bottom", fontsize=8)
    ax.set_ylim(0, vmax * 1.22 if vmax > 0 else 1)
    ax.grid(True, axis="y", alpha=0.3)

fig.suptitle("生成器重训两轮对比（B0 无 A 无 B，120 题）", fontsize=14, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.95])
out = os.path.join(BASE, "outputs", "retrain_r2", "fig_3way_compare.png")
fig.savefig(out, dpi=150)
print("saved", out)
