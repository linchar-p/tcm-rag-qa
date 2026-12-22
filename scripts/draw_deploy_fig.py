# -*- coding: utf-8 -*-
"""绘制《部署文档》插图：单机部署拓扑与资产挂载关系。

产物：outputs/figs/fig_deploy_部署拓扑.png
所有组件、路径、端口、体积取自实际工程与 check_deploy.py 自检结果。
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

C_PANEL_FC = "#F7FAFD"
C_PANEL_EC = "#B4C9DF"
C_BOX_FC = "#DCE9F6"
C_BOX_EC = "#2E5C8A"
C_KEY_FC = "#C8DDF2"
C_WARN_FC = "#FCEBD5"
C_WARN_EC = "#C98A2E"
C_OK_FC = "#E4EEE4"
C_OK_EC = "#5E8A5E"
C_TEXT = "#16283C"
C_ARROW = "#3E6288"


def box(ax, x0, y0, x1, y1, text, fc=C_BOX_FC, ec=C_BOX_EC, fs=9.0, bold=False, r=0.9):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0,
                                boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=1.2, zorder=2))
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center",
            fontsize=fs, color=C_TEXT, fontweight="bold" if bold else "normal",
            linespacing=1.5, zorder=3)


def arrow(ax, x0, y0, x1, y1, ls="-", color=C_ARROW):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>",
                                 mutation_scale=11, color=color, lw=1.3,
                                 linestyle=ls, zorder=4, shrinkA=1, shrinkB=1))


fig, ax = plt.subplots(figsize=(10.2, 6.4), dpi=200)
ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

# 三个区域面板
for x0, x1 in [(2, 18), (23, 66), (70, 98)]:
    ax.add_patch(FancyBboxPatch((x0, 13.5), x1 - x0, 69, boxstyle="round,pad=0,rounding_size=1.2",
                                fc=C_PANEL_FC, ec=C_PANEL_EC, lw=1.1, zorder=1))

ax.text(10, 86.2, "客户端", ha="center", fontsize=11, fontweight="bold", color=C_TEXT)
ax.text(44, 86.2, "应用服务  web_demo.py", ha="center", fontsize=11, fontweight="bold", color=C_TEXT)
ax.text(84, 86.2, "资产卷（路径相对工程根目录）", ha="center", fontsize=11, fontweight="bold", color=C_TEXT)

box(ax, 4, 64, 16, 78, "浏览器\nhttp://127.0.0.1:7860", fc=C_OK_FC, ec=C_OK_EC, fs=8.8)

# 应用服务内部（五层自上而下堆叠）
box(ax, 26, 73, 62, 81, "交互层  Gradio Blocks\n智能问答 · 历史记录 · 系统说明", fc=C_KEY_FC, bold=True, fs=9.0)
box(ax, 26, 60.5, 62, 70.5, "规则与后处理层（纯规则，不占显存）\n分诊分级 · 句级溯源 · 证候鉴别 · 禁忌扫描", fs=8.6)
box(ax, 26, 46.5, 62, 58, "检索层  召回 top10 → 精排 top5\nbge-base-zh-v1.5 + bge-reranker-v2-m3\n两模型常驻显存", fs=8.6)
box(ax, 26, 31.5, 62, 44, "生成层  Qwen2.5-1.5B-Instruct（4bit NF4）\n+ exp50/ep003 LoRA 适配器 · 贪心解码\nmax_new_tokens=384", fs=8.6)
box(ax, 26, 17.5, 62, 28.5, "持久化层  chat_history.py → SQLite\noutputs/history/chat_history.db\n检索 / CSV 导出 / 清空", fs=8.6)

# 浏览器 → 交互层
arrow(ax, 16, 73, 26, 77)

# 内部调用关系
arrow(ax, 44, 73, 44, 70.7)
arrow(ax, 44, 60.5, 44, 58.2)
arrow(ax, 44, 46.5, 44, 44.2)
arrow(ax, 44, 31.5, 44, 28.7)

# 资产卷（与消费该资产的层大致对齐）
box(ax, 72, 72, 96, 80.5, "models/  约 5.5 GB（只读）\n生成 / 向量 / 重排 三个模型目录", fc=C_WARN_FC, ec=C_WARN_EC, fs=8.3)
box(ax, 72, 60, 96, 68.5, "outputs/index/  约 101 MB（只读）\n向量矩阵 [68868 × 768]", fc=C_WARN_FC, ec=C_WARN_EC, fs=8.3)
box(ax, 72, 46.8, 96, 55.3, "outputs/exp50/adapters/ep003\n终版 LoRA 适配器 · 约 71 MB（只读）", fc=C_WARN_FC, ec=C_WARN_EC, fs=8.3)
box(ax, 72, 31.5, 96, 41.5, "data/  约 65 MB（只读）\nkb_chunks.jsonl  68,868 块\n5 个规则词表 JSON", fc=C_WARN_FC, ec=C_WARN_EC, fs=8.3)
box(ax, 72, 17.5, 96, 26.5, "outputs/history/（可写）\nchat_history.db · 导出 CSV", fc=C_PANEL_FC, ec=C_BOX_EC, fs=8.3)

# 应用 → 资产卷（水平虚线，避免压字）
arrow(ax, 66, 76.2, 72, 76.2, ls="--")
arrow(ax, 66, 64.2, 72, 64.2, ls="--")
arrow(ax, 66, 51.0, 72, 51.0, ls="--")
arrow(ax, 66, 36.5, 72, 36.5, ls="--")
arrow(ax, 66, 22.0, 72, 22.0, ls="--")

# 底部说明条
ax.add_patch(FancyBboxPatch((2, 2), 96, 9.5, boxstyle="round,pad=0,rounding_size=1.0",
                            fc="#EEF4FA", ec="#B4C9DF", lw=1.0, zorder=1))
ax.text(50, 8.6, "运行形态：Windows 本地（venv 直启）或 Docker Compose（同一入口；镜像仅含代码，模型/数据/索引/适配器以卷挂载）",
        ha="center", fontsize=8.5, color=C_TEXT)
ax.text(50, 4.8, "实测 GPU：NVIDIA GeForce RTX 4060 Laptop 8 GB（驱动 591.86）；网页服务常驻显存约 3.9 GB；服务端口 7860",
        ha="center", fontsize=8.5, color="#4B6075")

path = os.path.join(OUT, "fig_deploy_部署拓扑.png")
fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.05)
print("saved", path)
