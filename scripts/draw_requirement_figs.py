# -*- coding: utf-8 -*-
"""绘制《需求分析文档》中的三张示意图（对应 docs/需求分析.md 的 Mermaid 图）。

产物：
    outputs/figs/fig_架构图.png   总体架构（对应 §2.2）
    outputs/figs/fig_流程图.png   业务流程图（对应 §3）
    outputs/figs/fig_用例图.png   用户角色与用例图（对应 §4.2）

注意：本脚本仅用于 Word 排版插图；GitHub 上 md 文档仍由 Mermaid 原生渲染。
图中节点与连线顺序严格按 md 的 Mermaid 图逐条还原。
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs", "figs")
os.makedirs(OUT, exist_ok=True)

C_LAYER_FC = "#F2F7FC"
C_LAYER_EC = "#B4C9DF"
C_BOX_FC = "#DCE9F6"
C_BOX_EC = "#2E5C8A"
C_KEY_FC = "#C8DDF2"
C_TEXT = "#16283C"
C_ARROW = "#3E6288"
C_LINE = "#7E97B0"

# Word 中图片会被缩放到 15.5cm 宽，整体放大字号以保持可读
FS = 1.25


def box(ax, x0, y0, x1, y1, text, fc=C_BOX_FC, ec=C_BOX_EC, fs=10.5, bold=False, r=1.2, lw=1.2):
    p = FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle=f"round,pad=0,rounding_size={r}",
        fc=fc, ec=ec, lw=lw, zorder=2,
    )
    ax.add_patch(p)
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center",
            fontsize=fs * FS, color=C_TEXT, fontweight="bold" if bold else "normal",
            linespacing=1.45, zorder=3)
    return p


def arrow(ax, x0, y0, x1, y1, color=C_ARROW, lw=1.3, style="-|>", ls="-", ms=13, rad=0.0):
    a = FancyArrowPatch(
        (x0, y0), (x1, y1), arrowstyle=style,
        mutation_scale=ms, color=color, lw=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}", zorder=4, shrinkA=1, shrinkB=1,
    )
    ax.add_patch(a)


def line(ax, x0, y0, x1, y1, color=C_LINE, lw=1.0):
    ax.plot([x0, x1], [y0, y1], color=color, lw=lw, zorder=3, solid_capstyle="round")


def note(ax, x, y, text, fs=8.5, ha="left", color="#4B6075"):
    ax.text(x, y, text, ha=ha, va="center", fontsize=fs * FS, color=color, zorder=5)


def new_ax(w, h, xlim=(0, 100), ylim=(0, 100)):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    return fig, ax


def draw_arch():
    """对应 §2.2 总体架构：5 层自顶向下 L1 交互 → L2 规则 → L3 生成 → L4 检索 → L5 数据。"""
    fig, ax = new_ax(8.9, 8.9)

    layers = [
        (83, 98, "L1 交互层"),
        (63, 78, "L2 规则与后处理层"),
        (43, 58, "L3 生成层"),
        (23, 38, "L4 检索层"),
        (3, 18, "L5 数据层"),
    ]
    for y0, y1, name in layers:
        ax.add_patch(FancyBboxPatch(
            (6, y0), 93, y1 - y0, boxstyle="round,pad=0,rounding_size=1.0",
            fc=C_LAYER_FC, ec=C_LAYER_EC, lw=1.0, ls=(0, (4, 2)), zorder=1))
        ax.text(7.6, y1 - 2.4, name, ha="left", va="center", fontsize=10.5 * FS,
                color="#1F3A5F", fontweight="bold", zorder=3)

    # L1 交互层
    box(ax, 26, 85.2, 78, 93.6,
        "Gradio 三标签页面\n智能问答 / 历史记录 / 系统说明", fc=C_BOX_FC, fs=10.5)

    # L2 规则与后处理层
    box(ax, 9, 65.2, 50, 73.8, "TriageLayer\n14 条红旗征 → L1/L2/L3/L4", fc=C_BOX_FC, fs=10)
    box(ax, 54, 65.2, 96, 73.8, "ReasonLayer\n句级溯源 / 证候鉴别 / 反畏药对扫描", fc=C_BOX_FC, fs=10)

    # L3 生成层
    box(ax, 12, 45.2, 92, 53.8,
        "Qwen2.5-1.5B-Instruct（4bit）+ QLoRA 适配器\n greedy 解码", fc=C_KEY_FC, fs=10.5)

    # L4 检索层
    box(ax, 12, 25.2, 92, 33.8,
        "bge-base-zh-v1.5 向量召回 top10 → bge-reranker-v2-m3 精排 top5\n反向拼接（最相关放最后）",
        fc=C_BOX_FC, fs=10.5)

    # L5 数据层
    box(ax, 9, 5.0, 37, 13.4, "向量索引 + 知识块\n68,868", fc=C_BOX_FC, fs=9.6)
    box(ax, 40, 5.0, 66, 13.4, "规则与词表\n证型 283 / 禁忌 12 组 289 对\n分诊 14 条 / 术语 9,494", fc=C_BOX_FC, fs=8.3)
    box(ax, 69, 5.0, 97, 13.4, "SQLite\nchat_history", fc=C_BOX_FC, fs=9.6)

    # 层间流向（按 Mermaid 连线还原：UI→TR→RET→GEN→RL→UI）
    arrow(ax, 28, 85.2, 28, 73.8)          # UI -> TR
    note(ax, 29.5, 80.6, "① 用户提问，先过分诊层")

    # TR -> RET：跨过生成层，走左侧通道折线
    ax.plot([9, 3.6, 3.6], [69.5, 69.5, 29.5], color=C_ARROW, lw=1.3, zorder=4,
            solid_capstyle="round")
    arrow(ax, 3.6, 29.5, 12, 29.5)
    ax.text(0.9, 49.5, "② 分诊后进入检索", rotation=90, ha="center", va="center",
            fontsize=8.3 * FS, color="#4B6075", zorder=5)

    arrow(ax, 50, 33.8, 50, 45.2)          # RET -> GEN
    note(ax, 51.5, 40.6, "③ 检索上下文送入生成层")

    arrow(ax, 74, 53.8, 74, 65.2)          # GEN -> RL
    note(ax, 75.5, 60.6, "④ 生成答案交依据层核验")
    arrow(ax, 78, 73.8, 78, 85.2)          # RL -> UI
    note(ax, 79.5, 80.6, "⑤ 答案 + 依据返回")

    arrow(ax, 50, 13.4, 50, 25.2, ls=(0, (3, 2)))   # 索引 -> RET
    note(ax, 51.5, 20.6, "向量索引供检索层读取")

    ax.text(52, 0.2,
            "注：数据层同时向分诊层与依据层提供规则表与词表（证型库 / 禁忌规则 / 分诊规则 / 术语表）；界面写入 SQLite 历史记录。",
            ha="center", va="bottom", fontsize=7.6 * FS, color="#5B6B7C")

    path = os.path.join(OUT, "fig_架构图.png")
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    return path


def draw_flow():
    """对应 §3 业务流程图。"""
    fig, ax = new_ax(8.8, 9.86)

    steps = [
        ("A", "用户提问", 86),
        ("B", "分诊层：红旗征规则前置", 73),
        ("D", "检索层", 57),
        ("E", "bge-base-zh 向量召回 top10\n→ reranker 精排 top5", 43),
        ("F", "生成层：Qwen2.5-1.5B + QLoRA 适配器（greedy）", 29),
        ("G", "推理依据层：句级溯源 / 证候鉴别 / 反畏药对扫描", 15),
        ("H", "三标签网页：答案 + 来源卡片 + 依据面板", 1),
    ]
    # 主流程框 x 2..52，分支 C 在右 x 62..99
    cx = 27
    for _, text, y in steps:
        box(ax, 2, y - 4.6, 52, y + 4.6, text, fs=10.0)
    box(ax, 62, 42.4 - 4.6, 99, 42.4 + 4.6, "置顶就医卡片\n+ 触发词", fc="#FCEBD5", ec="#C98A2E", fs=10)

    # 主链箭头
    ys = [s[2] for s in steps]
    for a, b in zip(ys[1:], ys[:-1]):
        arrow(ax, cx, b - 4.6, cx, a + 4.6)
    note(ax, cx + 1.6, 64.6, "L3/L4 或未命中", fs=9)

    # B -> C（命中 L1/L2）
    arrow(ax, 52, 73, 62, 42.4, rad=-0.1)
    note(ax, 66.0, 64.0, "命中 L1/L2", fs=9, ha="left")
    # C -> D
    arrow(ax, 62, 42.4, 52, 57, rad=0.1)
    note(ax, 66.0, 53.0, "提示后仍继续回答", fs=8.8, ha="left")

    # 末尾 SQLite（H -> I）
    box(ax, 10, -16.5, 44, -8.5, "SQLite 历史记录", fc="#E4EEE4", ec="#5E8A5E", fs=10)
    arrow(ax, cx, 1 - 4.6, cx, -8.5)

    ax.set_ylim(-19, 93)

    path = os.path.join(OUT, "fig_流程图.png")
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    return path


def draw_usecase():
    """对应 §4.2 用例图。"""
    global FS
    FS = 1.45  # 用例图在 Word 中宽度较小，字号再放大一档
    fig, ax = new_ax(8.8, 8.8)

    # 角色
    box(ax, 2, 44, 20, 56, "普通用户", fc="#E3EEF9", ec="#2E5C8A", fs=10.5, bold=True)
    box(ax, 2, 2, 20, 13, "系统维护者", fc="#E3EEF9", ec="#2E5C8A", fs=10.5, bold=True)

    uses = [
        ("UC-01", "知识问答", 90),
        ("UC-02", "急症分诊提示", 79),
        ("UC-03", "依据核查", 68),
        ("UC-04", "证候鉴别", 57),
        ("UC-05", "禁忌药对提醒", 46),
        ("UC-06", "历史记录管理", 35),
        ("UC-07", "系统说明与边界告知", 24),
        ("UC-08", "更新知识库 / 规则 / 适配器", 11),
    ]
    for code, name, y in uses:
        box(ax, 44, y - 4.2, 98, y + 4.2, f"{code}  {name}", fc="#F4F8FC", ec="#2E5C8A", fs=10)

    # 普通用户 -> UC-01..07
    for code, name, y in uses[:7]:
        line(ax, 20, 50, 44, y)
    # 系统维护者 -> UC-08
    line(ax, 20, 7.5, 44, 11)

    path = os.path.join(OUT, "fig_用例图.png")
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    return path


if __name__ == "__main__":
    for p in (draw_arch(), draw_flow(), draw_usecase()):
        print("saved:", p)
