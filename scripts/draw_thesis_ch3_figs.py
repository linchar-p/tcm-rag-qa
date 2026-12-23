# -*- coding: utf-8 -*-
"""绘制本科毕业论文第3章黑白插图（黑字黑线白底，去底色与网格线）。

画布宽统一 6.0in、dpi=220，插入 Word 宽 13.6cm 后缩放比约 0.89，
图内字号 12pt 缩放后约 10.7pt，满足样例「缩放后文字≥五号」要求。

产物：
    docs/论文正文/figs/fig_ch3_usecase.png   图3.1 系统用例图
    docs/论文正文/figs/fig_ch3_flow.png      图3.2 业务流程图

内容严格对应 docs/需求分析.md §4.2 用例图与 §3 业务流程图。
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


def box(ax, x0, y0, x1, y1, text, fs=10.5, bold=False, r=1.2, lw=1.1):
    p = FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle=f"round,pad=0,rounding_size={r}",
        fc="white", ec=BLACK, lw=lw, zorder=2,
    )
    ax.add_patch(p)
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center",
            fontsize=fs * FS, color=BLACK, fontweight="bold" if bold else "normal",
            linespacing=1.45, zorder=3)
    return p


def arrow(ax, x0, y0, x1, y1, lw=1.1, style="-|>", ms=11, rad=0.0):
    a = FancyArrowPatch(
        (x0, y0), (x1, y1), arrowstyle=style,
        mutation_scale=ms, color=BLACK, lw=lw, linestyle="-",
        connectionstyle=f"arc3,rad={rad}", zorder=4, shrinkA=1, shrinkB=1,
    )
    ax.add_patch(a)


def line(ax, x0, y0, x1, y1, lw=0.9):
    ax.plot([x0, x1], [y0, y1], color=BLACK, lw=lw, zorder=3, solid_capstyle="round")


def note(ax, x, y, text, fs=9.0, ha="left"):
    ax.text(x, y, text, ha=ha, va="center", fontsize=fs * FS, color=BLACK, zorder=5)


def new_ax(w, h, xlim=(0, 100), ylim=(0, 100)):
    fig, ax = plt.subplots(figsize=(w, h), dpi=220)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    return fig, ax


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    return path


def draw_usecase():
    global FS
    FS = 1.2
    fig, ax = new_ax(6.0, 5.7)

    box(ax, 2, 43, 20, 55, "普通用户", fs=10.5, bold=True)
    box(ax, 2, 2, 20, 13, "系统维护者", fs=10.5, bold=True)

    uses = [
        ("UC-01", "知识问答", 91),
        ("UC-02", "急症分诊提示", 80),
        ("UC-03", "依据核查", 69),
        ("UC-04", "证候鉴别", 58),
        ("UC-05", "禁忌药对提醒", 47),
        ("UC-06", "历史记录管理", 36),
        ("UC-07", "系统说明与边界告知", 25),
        ("UC-08", "更新知识库/规则/适配器", 10),
    ]
    for code, name, y in uses:
        box(ax, 42, y - 4.2, 98, y + 4.2, f"{code}  {name}", fs=10)

    for _, _, y in uses[:7]:
        line(ax, 20, 49, 42, y)
    line(ax, 20, 7.5, 42, 10)

    return save(fig, "fig_ch3_usecase.png")


def draw_flow():
    global FS
    FS = 1.2
    fig, ax = new_ax(6.0, 6.6)
    ax.set_ylim(-19, 93)

    steps = [
        ("用户提问", 86),
        ("分诊层：红旗征规则前置", 73),
        ("检索层", 57),
        ("bge-base-zh召回top10\n→reranker精排top5", 43),
        ("生成层：Qwen2.5-1.5B\n+QLoRA适配器（greedy）", 29),
        ("推理依据层：句级溯源/\n证候鉴别/反畏药对扫描", 15),
        ("三标签网页：答案+来源卡片+依据面板", 1),
    ]
    cx = 27
    for text, y in steps:
        box(ax, 2, y - 4.8, 52, y + 4.8, text, fs=9.8)
    box(ax, 61, 42.4 - 5.0, 99, 42.4 + 5.0, "置顶就医卡片\n+触发词", fs=10)

    ys = [s[1] for s in steps]
    for a, b in zip(ys[1:], ys[:-1]):
        arrow(ax, cx, b - 4.8, cx, a + 4.8)
    note(ax, cx + 1.6, 64.6, "L3/L4或未命中", fs=8.8)

    arrow(ax, 52, 73, 61, 42.4, rad=-0.1)
    note(ax, 63.5, 64.0, "命中L1/L2", fs=8.8)
    arrow(ax, 61, 42.4, 52, 57, rad=0.1)
    note(ax, 64.0, 52.5, "提示后仍继续回答", fs=8.4)

    box(ax, 10, -16.5, 44, -8.5, "SQLite历史记录", fs=10)
    arrow(ax, cx, 1 - 4.8, cx, -8.5)

    return save(fig, "fig_ch3_flow.png")


if __name__ == "__main__":
    for p in (draw_usecase(), draw_flow()):
        print("saved:", p)
