# -*- coding: utf-8 -*-
"""绘制本科毕业论文第5章黑白插图（黑字黑线白底，去底色与网格线）。

沿用第3、4章统一标准：画布宽6.0in、dpi=220，xlim留足边距，pad=0.12，
图内基础字号约12pt，插入Word宽13.6cm后缩放后约10.7pt，满足样例「≥五号」要求。

产物（docs/论文正文/figs/）：
    fig_ch5_kb.png    图5.1 知识库构建与稠密索引生成流程
    fig_ch5_train.png 图5.2 生成器微调与适配器装配流程

内容严格对应 docs/源代码与运行说明.md、docs/系统设计.md，无推测。
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei"]
plt.rcParams["axes.unicode_minus"] = False

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "docs", "论文正文", "figs")
os.makedirs(OUT, exist_ok=True)

BLACK = "#000000"
FS = 1.2


def box(ax, x0, y0, x1, y1, text, fs=10.0, bold=False, r=1.0, lw=1.1, ls="-"):
    ax.add_patch(FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle=f"round,pad=0,rounding_size={r}",
        fc="white", ec=BLACK, lw=lw, ls=ls, zorder=2))
    if text:
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center",
                fontsize=fs * FS, color=BLACK, fontweight="bold" if bold else "normal",
                linespacing=1.45, zorder=3)


def arrow(ax, x0, y0, x1, y1, lw=1.1, style="-|>", ms=11, rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(
        (x0, y0), (x1, y1), arrowstyle=style,
        mutation_scale=ms, color=BLACK, lw=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}", zorder=4, shrinkA=1, shrinkB=1))


def note(ax, x, y, text, fs=9.8, ha="left", bold=False):
    ax.text(x, y, text, ha=ha, va="center", fontsize=fs * FS, color=BLACK,
            fontweight="bold" if bold else "normal", zorder=5, linespacing=1.35)


def new_ax(w, h, xlim=(-4, 104), ylim=(-2, 102)):
    fig, ax = plt.subplots(figsize=(w, h), dpi=220)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    return fig, ax


def save(fig, name, pad=0.12):
    path = os.path.join(OUT, name)
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=pad)
    plt.close(fig)
    return path


def draw_kb():
    """图5.1 知识库构建与稠密索引生成流程。"""
    fig, ax = new_ax(6.0, 6.2)

    note(ax, 50, 97.0, "主链路：文本知识库与向量索引", fs=10.0, ha="center", bold=True)
    steps = [
        (86, "原始中医药资料766份\n（教材、药典、公开权威资料）", 9.6),
        (71, "clean_corpus.py / build_corpus_v2.py\n清洗、切块、去重", 9.4),
        (56, "data/kb_chunks.jsonl\n68,868个带来源标注的知识块", 9.6),
        (41, "build_dense_index.py\nbge-base-zh-v1.5编码、CLS池化、L2归一", 9.2),
        (26, "outputs/index/bge_chunks_emb.npy\n向量矩阵[68868,768]", 9.4),
    ]
    for y, txt, fs in steps:
        box(ax, 8, y - 6.2, 92, y + 6.2, txt, fs=fs, r=0.9)
    for y_top, y_bot in [(79.8, 77.2), (64.8, 62.2), (49.8, 47.2), (34.8, 32.2)]:
        arrow(ax, 50, y_top, 50, y_bot, ms=10)

    note(ax, 50, 15.0, "并行派生资产（供检索、生成与评测使用）", fs=9.8, ha="center", bold=True)
    branches = [
        (5, 34, "train_v2.jsonl\n指令语料28,194条"),
        (36, 65, "lexicon.json\n领域术语9,494条"),
        (67, 96, "syndrome_kb.json\n证型表283条"),
    ]
    for x0, x1, txt in branches:
        box(ax, x0, 2.5, x1, 12.0, txt, fs=8.8, r=0.9)
    return save(fig, "fig_ch5_kb.png")


def draw_train():
    """图5.2 生成器微调与适配器装配流程。"""
    fig, ax = new_ax(6.0, 6.4)

    note(ax, 50, 97.5, "离线微调与逐轮评测", fs=10.0, ha="center", bold=True)
    box(ax, 5, 77, 47, 91, "指令语料train_v2.jsonl\n28,194条，评测集隔离", fs=9.2, r=0.9)
    box(ax, 53, 77, 95, 91, "基座Qwen2.5-1.5B-Instruct\n4bit NF4量化加载", fs=9.2, r=0.9)
    arrow(ax, 26, 77, 40, 70, ms=10)
    arrow(ax, 74, 77, 60, 70, ms=10)

    box(ax, 18, 56, 82, 70,
        "QLoRA微调：r=16、α=32\n dropout=0.05、lr=2e-4", fs=9.6, bold=True, r=0.9)
    arrow(ax, 50, 56, 50, 49, ms=10)

    box(ax, 18, 36, 82, 49, "累积训练并逐轮评测358题\n（ep001–ep010）", fs=9.6, r=0.9)
    arrow(ax, 50, 36, 50, 29, ms=10)

    box(ax, 18, 16, 82, 29, "最优轮次ep003适配器（71MB）\n依术语覆盖率、ROUGE-L、幻觉词/答判定", fs=9.0, bold=True, r=0.9)
    arrow(ax, 50, 16, 50, 9.5, ms=10)

    box(ax, 3, 1.5, 97, 9.5, "在线装配：量化基座挂载ep003→贪心解码生成（max_new_tokens=384）",
        fs=8.6, bold=True, r=0.9)
    return save(fig, "fig_ch5_train.png")


if __name__ == "__main__":
    for fn in (draw_kb, draw_train):
        print(fn())
