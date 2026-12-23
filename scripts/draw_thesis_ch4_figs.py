# -*- coding: utf-8 -*-
"""绘制本科毕业论文第4章黑白插图（黑字黑线白底，去底色与网格线）。

画布宽统一 6.0in、dpi=220，插入 Word 宽 13.6cm 后缩放比约 0.89，
图内字号 12pt 缩放后约 10.7pt，满足样例「缩放后文字≥五号」要求。

产物（docs/论文正文/figs/）：
    fig_ch4_arch.png   图4.1 系统总体分层架构
    fig_ch4_db.png     图4.2 数据库与数据文件设计
    fig_ch4_seq.png    图4.3 问答处理时序
    fig_ch4_proto.png  图4.4 Web界面原型

内容严格对应 docs/系统设计.md，无推测。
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
                linespacing=1.4, zorder=3)


def arrow(ax, x0, y0, x1, y1, lw=1.1, style="-|>", ms=11, rad=0.0, ls="-"):
    ax.add_patch(FancyArrowPatch(
        (x0, y0), (x1, y1), arrowstyle=style,
        mutation_scale=ms, color=BLACK, lw=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}", zorder=4, shrinkA=1, shrinkB=1))


def line(ax, x0, y0, x1, y1, lw=0.9, ls="-"):
    ax.plot([x0, x1], [y0, y1], color=BLACK, lw=lw, ls=ls, zorder=3, solid_capstyle="round")


def note(ax, x, y, text, fs=9.8, ha="left", bold=False):
    ax.text(x, y, text, ha=ha, va="center", fontsize=fs * FS, color=BLACK,
            fontweight="bold" if bold else "normal", zorder=5, linespacing=1.35)


def new_ax(w, h, xlim=(0, 100), ylim=(0, 100)):
    fig, ax = plt.subplots(figsize=(w, h), dpi=220)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    return fig, ax


def save(fig, name, pad=0.04):
    path = os.path.join(OUT, name)
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=pad)
    plt.close(fig)
    return path


def draw_arch():
    """图4.1 系统总体分层架构：五层，自上而下调用、自下而上返回。"""
    fig, ax = new_ax(6.0, 6.3)
    layers = [
        (83, 98, "L1 交互层 · web_demo.py"),
        (63, 78, "L2 规则与后处理层 · 纯规则，不占显存"),
        (43, 58, "L3 生成层 · Qwen2.5-1.5B + ep003 LoRA"),
        (23, 38, "L4 检索层 · bge 召回 + rerank 精排"),
        (3, 18, "L5 数据层 · 知识 / 规则 / 历史"),
    ]
    for y0, y1, name in layers:
        box(ax, 1, y0, 99, y1, "", r=1.0, lw=0.9, ls=(0, (4, 2)))
        note(ax, 2.4, y1 - 2.6, name, fs=10.0, bold=True)

    box(ax, 18, 85.0, 82, 93.2, "Gradio 三标签页面\n智能问答/历史记录/系统说明", fs=10.0, bold=True)
    box(ax, 3, 65.0, 48, 73.5, "TriageLayer 分诊层\n14条红旗征→L1/L2/L3/L4", fs=9.8)
    box(ax, 52, 65.0, 97, 73.5, "ReasonLayer 依据层\n句级溯源/证型鉴别/反畏扫描", fs=9.8)
    box(ax, 8, 45.0, 92, 53.5, "4bit NF4量化基座 + QLoRA适配器\n系统提示约束 + greedy解码", fs=10.0)
    box(ax, 4, 25.0, 96, 33.5, "bge-base-zh-v1.5召回top10\n→bge-reranker-v2-m3精排top5", fs=9.8)
    box(ax, 2, 5.0, 33, 13.5, "知识块68,868\n向量索引768维", fs=9.8)
    box(ax, 35, 5.0, 67, 13.5, "规则与词表\n证型283/禁忌289对\n分诊14条/术语9,494", fs=9.0)
    box(ax, 69, 5.0, 98, 13.5, "SQLite\nchat_history", fs=9.8)

    arrow(ax, 26, 85.0, 26, 73.5)
    note(ax, 27.5, 79.2, "①提问先过分诊层", fs=9.0)
    arrow(ax, 74, 73.5, 74, 85.0)
    note(ax, 75.5, 79.2, "⑤答案+依据返回", fs=9.0)
    arrow(ax, 26, 63.0, 26, 58.2)
    note(ax, 2.0, 60.6, "②分诊后进入检索", fs=9.0)
    arrow(ax, 50, 33.5, 50, 45.0)
    note(ax, 51.5, 39.2, "③检索上下文送生成层", fs=9.0)
    arrow(ax, 74, 53.5, 74, 65.0)
    note(ax, 74.5, 59.2, "④依据层核验", fs=9.0)
    arrow(ax, 50, 13.5, 50, 25.0, ls=(0, (3, 2)))
    note(ax, 51.5, 19.2, "索引供检索层读取", fs=9.0)
    return save(fig, "fig_ch4_arch.png")


def draw_db():
    """图4.2 数据库与数据文件设计：左SQLite表结构，右文件资产。"""
    fig, ax = new_ax(6.0, 5.6)
    note(ax, 3, 97, "①关系型数据库（chat_history单表）", fs=9.6, bold=True)
    box(ax, 3, 20, 50, 92, "", r=1.0, lw=0.9)
    note(ax, 5.5, 87.0, "chat_history", fs=11.0, bold=True)
    cols = [
        ("id", "INTEGER", "PK·自增主键"),
        ("session_id", "TEXT", "NOT NULL，默认default"),
        ("created_at", "TEXT", "NOT NULL，写入时间"),
        ("question", "TEXT", "NOT NULL，原始问题"),
        ("answer", "TEXT", "NOT NULL，答案全文"),
        ("sources", "TEXT", "DEFAULT ''，引用来源"),
    ]
    y = 79.5
    for name, typ, desc in cols:
        note(ax, 6, y, name, fs=9.8, bold=True)
        note(ax, 22, y, typ, fs=9.4)
        note(ax, 6, y - 4.2, desc, fs=9.0)
        line(ax, 5.5, y - 7.0, 47.5, y - 7.0, lw=0.7)
        y -= 9.6
    note(ax, 6, 22.5, "索引：created_at、session_id", fs=9.0)

    note(ax, 53, 97, "②文件型数据资产（JSONL/JSON/NPY）", fs=9.6, bold=True)
    box(ax, 53, 62, 98, 92, "", r=1.0, lw=0.9)
    note(ax, 55, 87.5, "知识库与索引", fs=10.5, bold=True)
    note(ax, 55, 80.5, "kb_chunks.jsonl  68,868块", fs=9.4)
    note(ax, 55, 74.5, "字段：id/source/title/text", fs=9.4)
    note(ax, 55, 68.5, "bge_chunks_emb.npy", fs=9.4)
    note(ax, 55, 63.5, "矩阵[68868,768]，约210MB", fs=9.0)

    box(ax, 53, 30, 98, 59, "", r=1.0, lw=0.9)
    note(ax, 55, 54.0, "规则与词表", fs=10.5, bold=True)
    note(ax, 55, 48.0, "triage_rules.json  14条分诊", fs=9.4)
    note(ax, 55, 42.5, "syndrome_kb.json  283证型", fs=9.4)
    note(ax, 55, 37.0, "contra_rules.json  289药对", fs=9.4)
    note(ax, 55, 32.0, "lexicon.json  9,494术语", fs=9.0)

    box(ax, 53, 8, 98, 29, "", r=1.0, lw=0.9)
    note(ax, 55, 24.5, "模型与评测", fs=10.5, bold=True)
    note(ax, 55, 18.0, "models/ Qwen2.5·bge·reranker", fs=9.4)
    note(ax, 55, 12.5, "eval_gen.jsonl  358题（隔离）", fs=9.0)

    arrow(ax, 50, 45, 53, 45, ms=10)
    note(ax, 50.5, 48.0, "写", fs=8.8)
    return save(fig, "fig_ch4_db.png")


def draw_seq():
    """图4.3 问答处理时序：七个参与方，纵向生命线。"""
    # 放宽xlim至(-4,106)，使最左(-0.2)与最右(103.2)方框完整落在坐标内不被裁切
    fig, ax = new_ax(6.0, 6.2, xlim=(-4, 106))
    actors = ["用户", "Gradio UI", "分诊层", "检索层", "生成层", "依据层", "SQLite"]
    xs = [7, 22, 37, 52, 67, 82, 96]
    for x, name in zip(xs, actors):
        box(ax, x - 7.2, 92, x + 7.2, 99, name, fs=9.2, bold=True, r=0.8, lw=1.0)
        line(ax, x, 92, x, 6, lw=0.8, ls=(0, (3, 3)))

    steps = [
        (0, 1, 88, "①输入问题"),
        (1, 2, 82, "②红旗征匹配"),
        (2, 1, 76, "③L1-L4就医卡片"),
        (1, 3, 70, "④向量召回+精排"),
        (3, 1, 64, "⑤top5知识块"),
        (1, 4, 58, "⑥参考资料+问题"),
        (4, 1, 52, "⑦生成答案"),
        (1, 5, 46, "⑧答案+知识块核验"),
        (5, 1, 40, "⑨溯源/鉴别/禁忌面板"),
        (1, 6, 34, "⑩写入问答+来源"),
        (1, 0, 27, "(11)答案+来源+依据"),
    ]
    for a, b, y, text in steps:
        x0, x1 = xs[a], xs[b]
        arrow(ax, x0, y, x1, y, lw=1.05, ms=10)
        mid = (x0 + x1) / 2
        note(ax, mid, y + 1.8, text, fs=9.0, ha="center", bold=True)

    note(ax, 50, 16, "分诊卡片置于依据面板最前：先告知处置动作，再给辨证依据；", fs=9.8, ha="center")
    note(ax, 50, 10, "依据层为确定性规则，不调用生成模型，不引入新的幻觉。", fs=9.8, ha="center")
    return save(fig, "fig_ch4_seq.png", pad=0.12)


def draw_proto():
    """图4.4 Web界面原型：三标签线框，主视图为智能问答页。"""
    fig, ax = new_ax(6.0, 6.3)
    box(ax, 2, 2, 98, 96, "", r=1.0, lw=1.3)
    box(ax, 2, 88, 98, 96, "中医药智能问答系统 | 检索增强生成·Qwen2.5-1.5B+ep003·证据可溯源",
        fs=9.2, bold=True, r=0.6, lw=1.1)

    tabs = [(4, 81, 30, 88, "智能问答（当前）"), (33, 81, 59, 88, "历史记录"), (62, 81, 92, 88, "系统说明")]
    for i, (x0, y0, x1, y1, t) in enumerate(tabs):
        box(ax, x0, y0, x1, y1, t, fs=9.6, bold=(i == 0), r=0.6)

    box(ax, 4, 40, 64, 79, "", r=0.8, lw=0.9)
    note(ax, 6, 76.5, "对话区（Chatbot）", fs=9.8, bold=True)
    for yy, who, txt in [(70, "用户", "我一说话就含糊，是不是中风？"),
                          (61, "系统", "已触发卒中红旗征：立即拨打120……"),
                          (52, "系统", "依据：教材·中医内科学（块c00…）……")]:
        box(ax, 6, yy - 3.8, 62, yy + 3.8, f"{who}：{txt}", fs=8.8, r=0.6, lw=0.9)
    box(ax, 6, 43.5, 50, 49.5, "问题输入框（回车提交）", fs=9.0, r=0.6, lw=0.9)
    box(ax, 51.5, 43.5, 62, 49.5, "发送/清空", fs=8.6, r=0.6, lw=0.9)

    box(ax, 66, 40, 96, 79, "", r=0.8, lw=0.9)
    note(ax, 68, 76.5, "侧栏：说明/边界/口径", fs=9.0, bold=True)
    box(ax, 68, 62, 94, 72, "依据本地知识库\n不作诊断依据", fs=8.6, r=0.6, lw=0.9)
    box(ax, 68, 45, 94, 59, "68,868块·9,494术语\nQwen2.5-1.5B\n4bit+LoRA·top5证据", fs=8.6, r=0.6, lw=0.9)

    box(ax, 4, 20, 96, 37, "", r=0.8, lw=0.9)
    note(ax, 6, 34.5, "①参考依据（top5来源卡片，逐条核对chunk_id）", fs=9.4, bold=True)
    box(ax, 6, 22.5, 94, 31.0, "教材·中医内科学c0023… | 教材·方剂学c0041… | 药典·甘草c0102… | …",
        fs=8.4, r=0.6, lw=0.9)
    box(ax, 4, 5, 96, 17, "", r=0.8, lw=0.9)
    note(ax, 6, 14.5, "②推理依据面板：分诊卡片→句级溯源→证型鉴别→禁忌警示→相关术语",
         fs=9.2, bold=True)
    box(ax, 6, 7.5, 94, 12.5, "L1立即急诊（拨打120）|无支撑句0|候选证型3（并列）|反畏命中0",
        fs=8.6, r=0.6, lw=0.9)
    return save(fig, "fig_ch4_proto.png")


if __name__ == "__main__":
    for p in (draw_arch(), draw_db(), draw_seq(), draw_proto()):
        print("saved:", p)
