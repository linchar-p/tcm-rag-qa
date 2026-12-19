# -*- coding: utf-8 -*-
"""绘制《系统设计文档》中的五张插图（对应 docs/系统设计.md 的 Mermaid 图）。

产物（outputs/figs/）：
    fig_sd_架构.png      系统总体分层架构       §3.1
    fig_sd_模块.png      模块结构与调用关系     §4.1
    fig_sd_时序.png      问答处理时序           §6.5
    fig_sd_数据库.png    数据库与数据文件设计   §5.1
    fig_sd_原型.png      Web 界面原型           §7.1

图中节点、字段、参数均取自真实代码（web_demo.py / reason_layer.py /
triage_layer.py / chat_history.py）与 README 数据口径表，无推测。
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
C_WARN_FC = "#FCEBD5"
C_WARN_EC = "#C98A2E"
C_OK_FC = "#E4EEE4"
C_OK_EC = "#5E8A5E"
C_TEXT = "#16283C"
C_ARROW = "#3E6288"
C_LINE = "#7E97B0"

FS = 1.25


def box(ax, x0, y0, x1, y1, text, fc=C_BOX_FC, ec=C_BOX_EC, fs=10, bold=False, r=1.0, lw=1.2):
    ax.add_patch(FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle=f"round,pad=0,rounding_size={r}",
        fc=fc, ec=ec, lw=lw, zorder=2))
    ax.text((x0 + x1) / 2, (y0 + y1) / 2, text, ha="center", va="center",
            fontsize=fs * FS, color=C_TEXT, fontweight="bold" if bold else "normal",
            linespacing=1.4, zorder=3)


def arrow(ax, x0, y0, x1, y1, color=C_ARROW, lw=1.3, style="-|>", ls="-", ms=12, rad=0.0):
    ax.add_patch(FancyArrowPatch(
        (x0, y0), (x1, y1), arrowstyle=style,
        mutation_scale=ms, color=color, lw=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}", zorder=4, shrinkA=1, shrinkB=1))


def line(ax, x0, y0, x1, y1, color=C_LINE, lw=1.0, ls="-"):
    ax.plot([x0, x1], [y0, y1], color=color, lw=lw, ls=ls, zorder=3, solid_capstyle="round")


def note(ax, x, y, text, fs=8.5, ha="left", color="#4B6075", bold=False):
    ax.text(x, y, text, ha=ha, va="center", fontsize=fs * FS, color=color,
            fontweight="bold" if bold else "normal", zorder=5)


def new_ax(w, h, xlim=(0, 100), ylim=(0, 100)):
    fig, ax = plt.subplots(figsize=(w, h), dpi=200)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    return fig, ax


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print("saved", name)
    return path


def draw_arch():
    """§3.1 系统总体架构：五层，自上而下调用、自下而上返回。"""
    fig, ax = new_ax(9.0, 9.0)
    layers = [
        (83, 98, "L1 交互层 · scripts/web_demo.py"),
        (63, 78, "L2 规则与后处理层 · 纯规则，不占显存"),
        (43, 58, "L3 生成层 · Qwen2.5-1.5B-Instruct + ep003 LoRA"),
        (23, 38, "L4 检索层 · bge 向量召回 + rerank 精排"),
        (3, 18, "L5 数据层 · 知识 / 规则 / 历史"),
    ]
    for y0, y1, name in layers:
        ax.add_patch(FancyBboxPatch(
            (1, y0), 98, y1 - y0, boxstyle="round,pad=0,rounding_size=1.0",
            fc=C_LAYER_FC, ec=C_LAYER_EC, lw=1.0, ls=(0, (4, 2)), zorder=1))
        note(ax, 2.4, y1 - 2.4, name, fs=9.5, color="#1F3A5F", bold=True)

    box(ax, 22, 85.2, 78, 93.6, "Gradio 三标签页面\n智能问答 / 历史记录 / 系统说明", fc=C_KEY_FC, fs=10.5, bold=True)
    box(ax, 4, 65.2, 48, 73.8, "TriageLayer 分诊层\n14 条红旗征 → L1/L2/L3/L4", fc=C_WARN_FC, ec=C_WARN_EC, fs=9.8)
    box(ax, 52, 65.2, 96, 73.8, "ReasonLayer 依据层\n句级溯源 / 证型鉴别 / 反畏药对扫描", fc=C_BOX_FC, fs=9.8)
    box(ax, 12, 45.2, 88, 53.8, "4bit NF4 量化基座 + QLoRA 适配器\n系统提示约束 + greedy 解码 max_new_tokens=384", fc=C_KEY_FC, fs=10.2)
    box(ax, 8, 25.2, 92, 33.8, "bge-base-zh-v1.5 向量召回 top10 → bge-reranker-v2-m3 精排 top5 → reverse 打包", fc=C_BOX_FC, fs=10.0)
    box(ax, 2, 5.0, 33, 13.4, "知识块 68,868\n向量索引 768 维", fs=9.4)
    box(ax, 35, 5.0, 67, 13.4, "规则与词表\n证型 283 / 禁忌 12 组 289 对\n分诊 14 条 / 术语 9,494", fs=8.6)
    box(ax, 69, 5.0, 98, 13.4, "SQLite\nchat_history", fc=C_OK_FC, ec=C_OK_EC, fs=9.6)

    arrow(ax, 28, 85.2, 28, 73.8)
    note(ax, 29.5, 79.5, "① 提问先过分诊层", fs=8.8)
    arrow(ax, 74, 73.8, 74, 85.2)
    note(ax, 75.5, 79.5, "⑤ 答案 + 依据返回", fs=8.8)
    arrow(ax, 26, 63.0, 26, 58.2)
    note(ax, 2.0, 60.6, "② 分诊后进入检索", fs=8.8)
    arrow(ax, 50, 33.8, 50, 45.2)
    note(ax, 51.5, 40.0, "③ 检索上下文送生成层", fs=8.8)
    arrow(ax, 74, 53.8, 74, 65.2)
    note(ax, 75.5, 60.0, "④ 生成结果交依据层核验", fs=8.8)
    arrow(ax, 50, 13.4, 50, 25.2, ls=(0, (3, 2)))
    note(ax, 51.5, 19.0, "索引供检索层读取", fs=8.8)

    note(ax, 50, 1.0, "注：数据层同时向分诊层与依据层提供规则表与词表；历史库仅在问答完成后写入一次。",
         fs=7.6, ha="center", color="#5B6B7C")
    return save(fig, "fig_sd_架构.png")


def draw_modules():
    """§4.1 模块结构：中心 web_demo.py，上=被调用流程，下=依赖资源。"""
    fig, ax = new_ax(9.4, 8.6)
    box(ax, 34, 46, 66, 60, "web_demo.py\n界面装配与问答编排", fc=C_KEY_FC, fs=11, bold=True, r=1.6)

    # 上层：被主流程调用的三个函数/回调
    top = [
        (2, 78, 33, 92, "retrieve()\n向量 top10 → rerank top5", C_BOX_FC, C_BOX_EC),
        (35, 78, 66, 92, "answer()\n检索→生成→核验→写库", C_BOX_FC, C_BOX_EC),
        (68, 78, 99, 92, "submit_question()\nreset_chat() 等回调", C_BOX_FC, C_BOX_EC),
    ]
    for x0, y0, x1, y1, text, fc, ec in top:
        box(ax, x0, y0, x1, y1, text, fc=fc, ec=ec, fs=9)
    for x in (17.5, 50.5, 83.5):
        arrow(ax, x, 78, x, 60, lw=1.2)

    # 下层：四个依赖模块
    bottom = [
        (2, 12, 33, 38, "triage_layer.py\nTriageLayer\n红旗征 → L1/L2/L3/L4", C_WARN_FC, C_WARN_EC),
        (35, 12, 66, 38, "reason_layer.py\nReasonLayer\n溯源 / 鉴别 / 反畏扫描", C_BOX_FC, C_BOX_EC),
        (68, 12, 99, 38, "chat_history.py\nSQLite 增删改查\n历史检索 / CSV 导出", C_OK_FC, C_OK_EC),
    ]
    for x0, y0, x1, y1, text, fc, ec in bottom:
        box(ax, x0, y0, x1, y1, text, fc=fc, ec=ec, fs=9)
    for x in (17.5, 50.5, 83.5):
        arrow(ax, x, 46, x, 38, lw=1.2, color=C_ARROW)

    box(ax, 12, 1, 88, 8, "models/ + outputs/index + data/*.json(l)：基座 · bge · reranker · 向量矩阵 · 知识块 · 规则 · 词表",
        fc=C_LAYER_FC, ec=C_LAYER_EC, fs=8.6)
    note(ax, 50, 43, "主流程向下调用规则/持久化/依据层，三层共同读取底层数据资源。",
         fs=8, ha="center", color="#4B6075")
    return save(fig, "fig_sd_模块.png")


def draw_seq():
    """§6.5 问答处理时序：七个参与方，纵向生命线。"""
    fig, ax = new_ax(10.5, 9.2)
    actors = ["用户", "Gradio UI\nweb_demo", "分诊层\nTriageLayer", "检索层\nretrieve",
              "生成层\nQwen+LoRA", "依据层\nReasonLayer", "SQLite\nchat_history"]
    xs = [7, 22, 37, 52, 67, 82, 96]
    for x, name in zip(xs, actors):
        box(ax, x - 7, 92, x + 7, 99, name, fc=C_LAYER_FC, ec=C_LAYER_EC, fs=8.2, r=0.8, bold=True)
        line(ax, x, 92, x, 6, color=C_LINE, lw=0.9, ls=(0, (3, 3)))

    steps = [
        (0, 1, 88, "① 输入问题", C_ARROW),
        (1, 2, 82, "② 红旗征匹配", C_ARROW),
        (2, 1, 76, "③ L1–L4 就医卡片", C_WARN_EC),
        (1, 3, 70, "④ 向量召回 + 精排", C_ARROW),
        (3, 1, 64, "⑤ top5 知识块", C_ARROW),
        (1, 4, 58, "⑥ 参考资料 + 问题", C_ARROW),
        (4, 1, 52, "⑦ 生成答案（greedy）", C_ARROW),
        (1, 5, 46, "⑧ 答案 + 知识块核验", C_ARROW),
        (5, 1, 40, "⑨ 溯源/鉴别/禁忌面板", C_ARROW),
        (1, 6, 34, "⑩ 写入问答 + 来源", C_OK_EC),
        (1, 0, 27, "(11) 答案 + 来源卡片 + 依据", C_ARROW),
    ]
    for a, b, y, text, color in steps:
        x0, x1 = xs[a], xs[b]
        arrow(ax, x0, y, x1, y, color=color, lw=1.15, ms=10)
        mid = (x0 + x1) / 2
        note(ax, mid, y + 1.7, text, fs=7.6, ha="center", color=color, bold=True)

    note(ax, 50, 16, "分诊卡片置于依据面板最前：先告知「现在该做什么」，再给出辨证依据；",
         fs=8.4, ha="center", color="#4B6075")
    note(ax, 50, 11, "依据层为确定性规则，不调用生成模型，不引入新的幻觉。",
         fs=8.4, ha="center", color="#4B6075")
    return save(fig, "fig_sd_时序.png")


def draw_db():
    """§5.1 数据库与数据文件设计：左 SQLite 表结构，右文件资产。"""
    fig, ax = new_ax(9.6, 8.6)
    note(ax, 3, 97, "① 关系型数据库（唯一一张表），由 chat_history.py 管理", fs=10, color="#1F3A5F", bold=True)
    box(ax, 3, 20, 50, 92, "", fc="#FBFCFE", ec=C_LAYER_EC, r=1.2)
    note(ax, 5.5, 87.0, "chat_history", fs=11, color="#1F3A5F", bold=True)
    cols = [
        ("id", "INTEGER", "PK · AUTOINCREMENT", "自增主键"),
        ("session_id", "TEXT", "NOT NULL", "会话标识，默认 default"),
        ("created_at", "TEXT", "NOT NULL", "写入时间 YYYY-MM-DD HH:MM:SS"),
        ("question", "TEXT", "NOT NULL", "原始问题"),
        ("answer", "TEXT", "NOT NULL", "生成答案全文"),
        ("sources", "TEXT", "DEFAULT ''", "本次引用来源（分号拼接）"),
    ]
    y = 81.5
    for name, typ, cons, desc in cols:
        note(ax, 6, y, name, fs=9, color="#1F3A5F", bold=True)
        note(ax, 17, y, typ, fs=8.6)
        note(ax, 31, y, cons, fs=8.4, color="#35506B")
        note(ax, 7, y - 4.2, desc, fs=7.8, color="#5B6B7C")
        line(ax, 5.5, y - 7.0, 47.5, y - 7.0, color="#D6E2EE", lw=0.8)
        y -= 10.3
    note(ax, 6, 22.5, "索引：idx_chat_created(created_at) · idx_chat_session(session_id)",
         fs=8.0, color="#2E5C8A")

    note(ax, 53, 97, "② 文件型数据资产（JSONL / JSON / NPY）", fs=10, color="#1F3A5F", bold=True)
    box(ax, 53, 62, 98, 92, "", fc="#FBFCFE", ec=C_LAYER_EC, r=1.2)
    note(ax, 55.5, 87.5, "知识库与索引", fs=10.5, color="#1F3A5F", bold=True)
    note(ax, 55.5, 81.0, "data/kb_chunks.jsonl  68,868 块", fs=8.8)
    note(ax, 55.5, 75.5, "字段：id / source / title / text", fs=8.8)
    note(ax, 55.5, 70.0, "outputs/index/bge_chunks_emb.npy", fs=8.8)
    note(ax, 55.5, 64.5, "向量矩阵 [68868, 768]，常驻显存约 210 MB", fs=8.6)

    box(ax, 53, 32, 98, 59, "", fc="#FBFCFE", ec=C_LAYER_EC, r=1.2)
    note(ax, 55.5, 54.5, "规则与词表", fs=10.5, color="#1F3A5F", bold=True)
    note(ax, 55.5, 48.0, "triage_rules.json  14 条分诊规则（L1–L4）", fs=8.8)
    note(ax, 55.5, 42.5, "syndrome_kb.json  283 证型（263 带舌脉）", fs=8.8)
    note(ax, 55.5, 37.0, "contra_rules.json  12 组 / 289 药对", fs=8.8)
    note(ax, 55.5, 34.0, "lexicon.json 9,494 术语 · symptom_alias.json 口语映射", fs=8.4)

    box(ax, 53, 8, 98, 29, "", fc="#FBFCFE", ec=C_LAYER_EC, r=1.2)
    note(ax, 55.5, 24.5, "模型与评测", fs=10.5, color="#1F3A5F", bold=True)
    note(ax, 55.5, 18.0, "models/  Qwen2.5-1.5B · bge · reranker", fs=8.8)
    note(ax, 55.5, 12.5, "data/eval_gen.jsonl  358 题（与训练/索引隔离）", fs=8.8)

    arrow(ax, 50, 45, 53, 45, color=C_OK_EC, lw=1.4)
    note(ax, 50.6, 47.5, "写", fs=7.6, color=C_OK_EC)
    return save(fig, "fig_sd_数据库.png")


def draw_proto():
    """§7.1 Web 界面原型：三标签线框，主视图为智能问答页。"""
    fig, ax = new_ax(9.2, 9.6)
    ax.add_patch(FancyBboxPatch(
        (2, 2), 96, 94, boxstyle="round,pad=0,rounding_size=1.2",
        fc="#FFFFFF", ec=C_BOX_EC, lw=1.6, zorder=1))
    box(ax, 2, 88, 98, 96, "中医药智能问答系统   |   检索增强生成 · Qwen2.5-1.5B + ep003 终版微调 · 证据可溯源",
        fc=C_KEY_FC, ec=C_KEY_FC, fs=9.2, bold=True, r=0.6)

    tabs = [(4, 81, 30, 88, "智能问答（当前）"), (33, 81, 59, 88, "历史记录"), (62, 81, 92, 88, "系统说明")]
    for i, (x0, y0, x1, y1, t) in enumerate(tabs):
        box(ax, x0, y0, x1, y1, t, fc=C_KEY_FC if i == 0 else C_LAYER_FC,
            ec=C_BOX_EC, fs=9.2, bold=(i == 0), r=0.6)

    box(ax, 4, 40, 68, 79, "", fc="#FBFCFE", ec=C_LAYER_EC, r=0.8)
    note(ax, 6, 76.5, "对话区（Chatbot）", fs=9.5, color="#1F3A5F", bold=True)
    for yy, who, txt in [(70, "用户", "我一说话就含糊，是不是中风？"),
                          (61, "系统", "已触发卒中红旗征：立即拨打 120……"),
                          (52, "系统", "依据：教材·中医内科学（块 c00…）……")]:
        box(ax, 7, yy - 3.6, 65, yy + 3.6, f"{who}：{txt}",
            fc=C_WARN_FC if who == "用户" else C_BOX_FC,
            ec=C_WARN_EC if who == "用户" else C_BOX_EC, fs=8.2, r=0.6)
    box(ax, 7, 43.5, 52, 49.5, "问题输入框（回车提交）", fc="#FFFFFF", ec=C_BOX_EC, fs=8.6, r=0.6)
    box(ax, 54, 43.5, 65, 49.5, "发送 / 清空", fc=C_OK_FC, ec=C_OK_EC, fs=8.6, r=0.6)

    box(ax, 70, 40, 96, 79, "", fc="#FBFCFE", ec=C_LAYER_EC, r=0.8)
    note(ax, 72, 76.5, "侧栏：说明 / 边界 / 口径", fs=8.6, color="#1F3A5F", bold=True)
    box(ax, 72, 63, 94, 72, "答案严格依据本地知识库；\n仅供学习，不作诊断依据。", fc=C_WARN_FC, ec=C_WARN_EC, fs=8.2, r=0.6)
    box(ax, 72, 45, 94, 60, "知识块 68,868 · 术语 9,494\n基座 Qwen2.5-1.5B\n4bit + LoRA · top5 证据", fc=C_BOX_FC, ec=C_BOX_EC, fs=8.2, r=0.6)

    box(ax, 4, 20, 96, 37, "", fc="#FBFCFE", ec=C_LAYER_EC, r=0.8)
    note(ax, 6, 34.5, "① 参考依据（top5 来源卡片，逐条可核对 chunk_id）", fs=9.2, color="#1F3A5F", bold=True)
    box(ax, 7, 22.5, 93, 31.5, "教材·中医内科学 c0023…   |   教材·方剂学 c0041…   |   药典·甘草 c0102…   |   …",
        fc=C_BOX_FC, ec=C_BOX_EC, fs=8.4, r=0.6)
    box(ax, 4, 5, 96, 17, "", fc="#FBFCFE", ec=C_LAYER_EC, r=0.8)
    note(ax, 6, 14.5, "② 推理依据面板：分诊卡片 → 句级溯源 → 证型鉴别 → 禁忌警示 → 相关术语",
         fs=9.2, color="#1F3A5F", bold=True)
    box(ax, 7, 7.5, 93, 12.5, "L1 立即急诊（拨打 120）｜无支撑句 0｜候选证型 3（并列）｜反畏命中 0",
        fc=C_WARN_FC, ec=C_WARN_EC, fs=8.4, r=0.6)
    return save(fig, "fig_sd_原型.png")


if __name__ == "__main__":
    draw_arch()
    draw_modules()
    draw_seq()
    draw_db()
    draw_proto()
