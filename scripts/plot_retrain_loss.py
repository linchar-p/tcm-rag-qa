# -*- coding: utf-8 -*-
"""从 train_history.json 绘制 loss 曲线，供实验记录 Word 使用。

用法：python scripts/plot_retrain_loss.py --round r1|r2
"""
import argparse
import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--round", default="r1", choices=["r1", "r2"])
args = ap.parse_args()
RDIR = os.path.join(BASE, "outputs", "retrain_" + args.round)
HIST = os.path.join(RDIR, "train_history.json")
OUT = os.path.join(RDIR, "fig_loss_curve.png")

d = json.load(open(HIST, encoding="utf-8"))
hist = d["log_history"]
steps = [x["step"] for x in hist if "loss" in x]
losses = [x["loss"] for x in hist if "loss" in x]
eps = [x["epoch"] for x in hist if "loss" in x]

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(steps, losses, marker="o", markersize=3, linewidth=1.5, color="#c0392b", label="Train loss")
ax.set_xlabel("Optimizer step", fontsize=11)
ax.set_ylabel("Loss", fontsize=11)
ax.set_title(f"RAG 格式对齐重训 Loss 曲线（{args.round.upper()}：{d.get('n_samples', '?')} 条 × 2 epoch）", fontsize=12)
ax.grid(True, alpha=0.3)
ax.legend()
# 标注每 epoch 分界
if eps:
    for e in sorted(set(round(x) for x in eps)):
        idxs = [i for i, v in enumerate(eps) if round(v) == e]
        if idxs:
            ax.axvline(steps[idxs[0]], color="gray", linestyle="--", alpha=0.5)
            ax.text(steps[idxs[0]], max(losses) * 0.98, f" epoch {e}", fontsize=8, color="gray")
fig.tight_layout()
fig.savefig(OUT, dpi=150)
print("saved", OUT, "| points", len(steps),
      "| loss", round(losses[0], 3) if losses else None, "->", round(losses[-1], 3) if losses else None)
