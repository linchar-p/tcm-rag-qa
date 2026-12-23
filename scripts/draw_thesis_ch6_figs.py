# -*- coding: utf-8 -*-
"""绘制本科毕业论文第6章黑白插图（黑字黑线白底，去底色与网格线）。

沿用第3、4、5章统一标准：画布宽6.0in、dpi=220，图内基础字号约12pt，
插入Word宽13.6cm后缩放后约10.7pt，满足样例「≥五号」要求。
所有图形只用黑白灰与填充纹理（hatch），彩色0%，无网格线。

产物（docs/论文正文/figs/）：
    fig_ch6_main.png   图6.1 四组实验设置四项指标对比
    fig_ch6_epoch.png  图6.2 训练损失与生成质量随轮次变化
    fig_ch6_retr.png   图6.3 检索覆盖天花板与端到端覆盖率对比

数据全部来自 outputs/exp50/epoch_metrics_full358.jsonl、
outputs/exp50/static_arms_full358.json、outputs/exp50/实验总表.md，无编造。
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "docs", "论文正文", "figs")
os.makedirs(OUT, exist_ok=True)

BLACK = "#000000"
FS = 12.0
HATCHES = ["", "///", "...", "xxx"]


def style_ax(ax):
    ax.set_facecolor("white")
    ax.grid(False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(BLACK)
        ax.spines[s].set_linewidth(1.0)
    ax.tick_params(colors=BLACK, labelsize=FS - 0.5, length=3, width=0.9)
    for lab in ax.get_xticklabels() + ax.get_yticklabels():
        lab.set_color(BLACK)


def save(fig, name, pad=0.12):
    path = os.path.join(OUT, name)
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=pad)
    plt.close(fig)
    return path


def draw_main():
    """图6.1 四组实验设置四项指标对比（2×2子图，黑白纹理区分）."""
    groups = ["基座", "基座+RAG", "微调", "微调+RAG"]
    # 顺序：base / rag_only / ft_only / ft_rag（ep003, 358题）
    data = [
        ("术语覆盖率（↑）", [0.2892, 0.3010, 0.3631, 0.3792], "0.28", "0.40", "{:.3f}", 0.010),
        ("ROUGE-L F1（↑）", [18.459, 22.788, 24.840, 25.579], "17", "27", "{:.1f}", 1.2),
        ("幻觉词/答（↓）", [1.3771, 1.2793, 1.1201, 1.1480], "1.0", "1.5", "{:.2f}", 0.05),
        ("截断率%（↓）", [1.40, 3.91, 0.28, 0.28], "0", "4.6", "{:.2f}", 0.12),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(6.2, 5.0), dpi=220)
    x = np.arange(len(groups))
    for ax, (title, vals, ymin, ymax, fmt, voff) in zip(axes.flat, data):
        style_ax(ax)
        for i, v in enumerate(vals):
            ax.bar(x[i], v, width=0.62, facecolor="white", edgecolor=BLACK,
                   linewidth=1.0, hatch=HATCHES[i], zorder=2)
            ax.text(x[i], v + voff, fmt.format(v), ha="center", va="bottom",
                    fontsize=FS - 1.0, color=BLACK, zorder=3)
        ax.set_title(title, fontsize=FS, color=BLACK, fontweight="bold", pad=5)
        ax.set_xticks(x)
        ax.set_xticklabels(groups, fontsize=FS - 1.0, color=BLACK)
        ax.set_ylim(float(ymin), float(ymax))
    fig.subplots_adjust(left=0.075, right=0.985, top=0.84, bottom=0.075,
                        wspace=0.28, hspace=0.46)
    # 顶部统一图例说明纹理对应四组（单独占用顶部空间，避免压住子图标题）
    from matplotlib.patches import Patch
    handles = [Patch(facecolor="white", edgecolor=BLACK, hatch=h, label=g)
               for h, g in zip(HATCHES, groups)]
    fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False,
               fontsize=FS - 0.5, labelcolor=BLACK, bbox_to_anchor=(0.5, 0.995),
               handlelength=1.4, columnspacing=1.2)
    return save(fig, "fig_ch6_main.png", pad=0.12)


def draw_epoch():
    """图6.2 训练损失与生成质量随轮次变化（双面板折线）."""
    ep = np.arange(1, 11)
    loss = [1.8686, 1.7084, 1.5795, 1.4647, 1.3604, 1.2655, 1.1685, 1.0690, 0.9745, 0.9013]
    comp = [0.8733, 0.8683, 0.8966, 0.8762, 0.8821, 0.8582, 0.8560, 0.8694, 0.8498, 0.8152]
    cov = [0.3709, 0.3671, 0.3792, 0.3675, 0.3752, 0.3687, 0.3669, 0.3702, 0.3656, 0.3566]

    fig, axes = plt.subplots(2, 1, figsize=(6.0, 5.6), dpi=220, sharex=True)

    ax = axes[0]
    style_ax(ax)
    ax.plot(ep, loss, color=BLACK, lw=1.6, marker="o", ms=4.5, mfc="white",
            mec=BLACK, mew=1.0, zorder=3)
    ax.set_title("（a）训练损失随轮次单调下降", fontsize=FS, color=BLACK,
                 fontweight="bold", pad=5)
    ax.set_ylabel("训练损失", fontsize=FS - 0.5, color=BLACK)
    ax.set_ylim(0.8, 2.0)
    ax.set_yticks([0.8, 1.2, 1.6, 2.0])
    for i in (0, 2, 9):
        ax.annotate("{:.3f}".format(loss[i]), (ep[i], loss[i]),
                    textcoords="offset points", xytext=(0, 7), ha="center",
                    fontsize=FS - 1.5, color=BLACK)

    ax = axes[1]
    style_ax(ax)
    ax.plot(ep, comp, color=BLACK, lw=1.6, marker="o", ms=4.5, mfc="white",
            mec=BLACK, mew=1.0, label="综合分", zorder=3)
    ax.plot(ep, cov, color=BLACK, lw=1.6, ls="--", marker="s", ms=4.5,
            mfc="white", mec=BLACK, mew=1.0, label="术语覆盖率", zorder=3)
    ax.set_title("（b）生成质量在ep003达峰后回落", fontsize=FS, color=BLACK,
                 fontweight="bold", pad=5)
    ax.set_ylabel("综合分 / 覆盖率", fontsize=FS - 0.5, color=BLACK)
    ax.set_xlabel("训练轮次", fontsize=FS - 0.5, color=BLACK)
    ax.set_xticks(ep)
    ax.set_ylim(0.33, 0.93)
    # 标出ep003最优点（标注置于标题下方的空白带，避免与标题重叠）
    ax.axvline(3, color=BLACK, lw=0.9, ls=":", zorder=1)
    ax.annotate("ep003最优 0.8966", (3, comp[2]), textcoords="offset points",
                xytext=(18, -26), ha="left", fontsize=FS - 1.5, color=BLACK,
                arrowprops=dict(arrowstyle="->", color=BLACK, lw=0.9))
    ax.legend(loc="center left", bbox_to_anchor=(0.01, 0.55), frameon=False,
              fontsize=FS - 1.0, labelcolor=BLACK, ncol=2)

    fig.subplots_adjust(left=0.135, right=0.985, top=0.925, bottom=0.095, hspace=0.42)
    return save(fig, "fig_ch6_epoch.png", pad=0.12)


def draw_retr():
    """图6.3 检索覆盖天花板与端到端覆盖率对比（双系列：柱=检索天花板，折线=端到端覆盖率）."""
    schemes = ["top5", "top7", "top10", "termfill", "清洗语料\ntop5"]
    ceil = [0.4561, 0.4996, 0.5364, 0.4794, 0.4632]
    e2e = [0.3809, 0.3742, 0.3702, 0.3778, 0.3722]
    x = np.arange(len(schemes))
    fig, ax = plt.subplots(figsize=(6.0, 4.2), dpi=220)
    style_ax(ax)
    # 柱：检索端参考术语召回率（天花板）
    for i, v in enumerate(ceil):
        ax.bar(x[i], v, width=0.56, facecolor="white", edgecolor=BLACK,
               linewidth=1.0, hatch="///", zorder=2)
        ax.text(x[i], v + 0.010, "{:.3f}".format(v), ha="center", va="bottom",
                fontsize=FS - 1.5, color=BLACK, zorder=3)
    # 折线：端到端术语覆盖率（实测，ep003 batch2 统一口径）
    ax.plot(x, e2e, color=BLACK, lw=1.8, ls="-", marker="o", markersize=5.5,
            markerfacecolor=BLACK, markeredgecolor=BLACK, zorder=5)
    for i, v in enumerate(e2e):
        ax.text(x[i], v - 0.024, "{:.3f}".format(v), ha="center", va="top",
                fontsize=FS - 1.5, color=BLACK, zorder=6,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    ax.set_xticks(x)
    ax.set_xticklabels(schemes, fontsize=FS - 1.0, color=BLACK)
    ax.set_ylabel("参考术语召回率 / 覆盖率", fontsize=FS - 0.5, color=BLACK)
    ax.set_ylim(0, 0.62)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6])
    ax.set_title("检索天花板提高，端到端覆盖率不随之提升",
                 fontsize=FS, color=BLACK, fontweight="bold", pad=6)
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    handles = [Patch(facecolor="white", edgecolor=BLACK, hatch="///",
                     label="检索参考术语召回率（天花板）"),
               Line2D([0], [0], color=BLACK, lw=1.8, ls="-", marker="o",
                      markersize=5.5, label="端到端术语覆盖率（实测）")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.19),
              frameon=False, fontsize=FS - 1.0, labelcolor=BLACK, ncol=1)
    fig.subplots_adjust(left=0.145, right=0.975, top=0.90, bottom=0.24)
    return save(fig, "fig_ch6_retr.png", pad=0.12)


if __name__ == "__main__":
    for fn in (draw_main, draw_epoch, draw_retr):
        print(fn())
