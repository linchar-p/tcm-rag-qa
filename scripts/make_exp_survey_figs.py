# -*- coding: utf-8 -*-
"""为新增实验结果生成图表（供 PPT 插入）
输出：outputs/exp_survey/fig_expA_alpha.png  fig_expC_robustness.png  fig_expD_curation.png
"""
import os, sys, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "exp_survey")
os.makedirs(OUT, exist_ok=True)

# 中文字体
for cand in ["Microsoft YaHei", "SimHei", "msyh.ttc", "C:/Windows/Fonts/msyh.ttc"]:
    try:
        if cand.endswith(".ttc"):
            font_manager.fontManager.addfont(cand)
            plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
        else:
            plt.rcParams["font.sans-serif"] = [cand]
        break
    except Exception:
        continue
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["font.size"] = 11

NAVY = "#1F3A5F"
GOLD = "#C08A2E"
BLUE = "#378ADD"
GRAY = "#5B7C99"
RED = "#C0392B"
GREEN = "#3B7D23"

# ============ 图1：实验A α 扫描 ============
pA = os.path.join(OUT, "expA_hybrid_alpha.json")
if os.path.exists(pA):
    d = json.load(open(pA, encoding="utf-8"))
    rows = d["alpha_sweep"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    ax = axes[0]
    xs = [r["alpha"] for r in rows]
    tr = [r["term_recall"] for r in rows]
    hr = [r["hit_rate"] for r in rows]
    ax.plot(xs, tr, "-o", color=NAVY, lw=2.2, ms=7, label="术语召回率")
    ax.plot(xs, hr, "-s", color=GOLD, lw=2.0, ms=6, label="检索命中率")
    for x, y in zip(xs, tr):
        ax.annotate(f"{y:.3f}", (x, y), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=9, color=NAVY)
    best = d["alpha_best"]["alpha"]
    ax.axvline(best, color=RED, ls="--", lw=1.4, alpha=0.8)
    ax.annotate(f"最优 α={best}", (best, min(tr) + 0.004), color=RED,
                fontsize=10, ha="left", xytext=(6, 0), textcoords="offset points")
    ax.set_xlabel("混合检索权重 α  （Sh = α·Ss + (1-α)·Sd）")
    ax.set_ylabel("指标值")
    ax.set_title("实验A：稀疏/稠密权重扫描（358 题 · 68868 块）", fontsize=12, color=NAVY, pad=10)
    ax.set_xticks(xs)
    ax.grid(alpha=0.25, ls=":")
    ax.legend(frameon=False, fontsize=10)
    ax.set_ylim(min(tr) - 0.03, max(tr) + 0.035)

    ax2 = axes[1]
    sv = d["single_vs_hybrid"]
    names = ["纯 BM25", "纯稠密\n(向量)", f"混合 α={best}"]
    vals = [sv["bm25_only"]["term_recall"], sv["dense_only"]["term_recall"],
            sv[f"hybrid_a{best}"]["term_recall"]]
    bars = ax2.bar(names, vals, color=[GRAY, BLUE, NAVY], width=0.5)
    for b, v in zip(bars, vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 0.003, f"{v:.3f}",
                 ha="center", fontsize=11, color=NAVY, fontweight="bold")
    ax2.set_ylabel("术语召回率")
    ax2.set_title("单路 vs 混合：稀疏与稠密确实互补", fontsize=12, color=NAVY, pad=10)
    ax2.grid(alpha=0.25, ls=":", axis="y")
    ax2.set_ylim(0, max(vals) + 0.05)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_expA_alpha.png"), dpi=155,
                facecolor="white", bbox_inches="tight")
    print("-> fig_expA_alpha.png")
    plt.close(fig)


# ============ 图2：实验C 鲁棒性四能力 ============
pC = os.path.join(OUT, "expC_robustness_gen.json")
pS = os.path.join(OUT, "expC_robustness_static.json")
if os.path.exists(pC):
    d = json.load(open(pC, encoding="utf-8"))
    st = json.load(open(pS, encoding="utf-8")) if os.path.exists(pS) else {}
    arms = list(d.keys())
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.3))

    # (1) ROUGE-L 对比
    ax = axes[0]
    labels, vals, cols = [], [], []
    base_rl = st.get("clean", {}).get("term_recall")
    for a in arms:
        m = d[a]
        labels.append({"cf_noise": "加噪声", "cf_cf": "加反事实", "cf_neg": "负向拒答"}.get(a, a))
        vals.append(m["rougeL_f1"])
        cols.append(NAVY if a == "cf_cf" else (GOLD if a == "cf_noise" else GRAY))
    if "clean" in st:
        pass
    bars = ax.bar(labels, vals, color=cols, width=0.5)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.25, f"{v:.1f}",
                ha="center", fontsize=11, color=NAVY, fontweight="bold")
    ax.set_ylabel("ROUGE-L F1 (%)")
    ax.set_title("扰动下的生成质量", fontsize=12, color=NAVY, pad=10)
    ax.grid(alpha=0.25, ls=":", axis="y")
    ax.set_ylim(0, max(vals) * 1.28)

    # (2) 幻觉率
    ax = axes[1]
    hl = [d[a]["halluc_per_answer"] for a in arms]
    hb = [d[a].get("baseline_halluc_per_answer") for a in arms]
    xs = range(len(arms))
    ax.bar([x - 0.19 for x in xs], hl, width=0.36, color=RED, label="扰动后")
    bb = [(x, v) for x, v in zip(xs, hb) if v is not None]
    if bb:
        ax.bar([x + 0.19 for x, v in bb], [v for _, v in bb], width=0.36,
               color=NAVY, label="干净基线")
    ax.set_xticks(list(xs))
    ax.set_xticklabels(labels)
    ax.set_ylabel("幻觉功效词 / 答案")
    ax.set_title("幻觉鲁棒性：噪声与反事实是否被照抄", fontsize=12, color=NAVY, pad=10)
    ax.grid(alpha=0.25, ls=":", axis="y")
    ax.legend(frameon=False, fontsize=9)
    ax.set_ylim(0, max(hl + [v for v in hb if v is not None]) * 1.3)

    # (3) 拒答率
    ax = axes[2]
    rr = [d[a]["refusal_rate"] * 100 for a in arms]
    rb = [d[a].get("base_model_refusal_rate_same_ids") for a in arms]
    xs = range(len(arms))
    ax.bar([x - 0.19 for x in xs], rr, width=0.36, color=GOLD, label="RAG 系统")
    bb = [(x, v * 100) for x, v in zip(xs, rb) if v is not None]
    if bb:
        ax.bar([x + 0.19 for x, v in bb], [v for _, v in bb], width=0.36,
               color=GRAY, label="基座（不检索）")
    for x, v in zip(xs, rr):
        ax.text(x - 0.19, v + 0.25, f"{v:.1f}%", ha="center", fontsize=9.5,
                color=GOLD, fontweight="bold")
    ax.set_xticks(list(xs))
    ax.set_xticklabels(labels)
    ax.set_ylabel("拒答率 (%)")
    ax.set_title("负向拒答：证据不足时几乎不敢拒答", fontsize=12, color=NAVY, pad=10)
    ax.grid(alpha=0.25, ls=":", axis="y")
    ax.legend(frameon=False, fontsize=9)
    ax.set_ylim(0, 10)          # 固定刻度，避免自动放大造成误读
    ax.axhline(10, color=GRAY, ls=":", lw=1, alpha=0.4)

    fig.suptitle("实验C：鲁棒性四能力实测（Survey §VI-C）", fontsize=13.5,
                 color=NAVY, y=1.02, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_expC_robustness.png"), dpi=155,
                facecolor="white", bbox_inches="tight")
    print("-> fig_expC_robustness.png")
    plt.close(fig)


# ============ 图3：实验D 上下文策展 ============
pD = os.path.join(OUT, "expD_context_curation.json")
if os.path.exists(pD):
    d = json.load(open(pD, encoding="utf-8"))
    s = d["summary"]
    names = list(s.keys())
    short = ["原始上下文", "朴素截断\n900字", "Recomp式\n抽取40%", "关键词\n抽取40%", "LLMLingua式\n词级删除"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))

    ax = axes[0]
    tr = [s[n]["term_recall"] for n in names]
    cr = [s[n]["chars_vs_base"] for n in names]
    xs = range(len(names))
    bars = ax.bar(xs, tr, color=[NAVY, RED, GOLD, RED, RED], width=0.55)
    for b, v, c in zip(bars, tr, cr):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.008, f"{v:.3f}",
                ha="center", fontsize=10.5, color=NAVY, fontweight="bold")
        ax.text(b.get_x() + b.get_width() / 2, 0.012, f"长度{c:.0%}",
                ha="center", fontsize=9, color="white", fontweight="bold")
    ax.set_xticks(list(xs))
    ax.set_xticklabels(short, fontsize=9.5)
    ax.set_ylabel("答案术语覆盖率")
    ax.set_ylim(0, max(tr) * 1.22)
    ax.grid(alpha=0.25, ls=":", axis="y")
    ax.set_title("上下文策展：保留了多少答案信息", fontsize=12, color=NAVY, pad=10)

    ax = axes[1]
    ax.plot(cr, tr, "-o", color=NAVY, lw=2.2, ms=8)
    off = {"原始上下文": (-30, 8), "朴素截断900字": (2, -14), "Recomp式抽取40%": (2, 8),
           "关键词抽取40%": (-46, -16), "LLMLingua式词级删除": (4, -16)}
    for x, y, n in zip(cr, tr, short):
        k = n.replace("\n", "")
        dx, dy = off.get(k, (4, 6))
        ax.annotate(k, (x, y), fontsize=8.5, color=GRAY,
                    textcoords="offset points", xytext=(dx, dy))
    ax.axhline(s["原始上下文（无策展）"]["term_recall"], color=GRAY, ls="--", lw=1.2, alpha=0.7)
    ax.set_xlabel("上下文长度（相对原始）")
    ax.set_ylabel("答案术语覆盖率")
    ax.set_title("长度-信息量权衡：Recomp 落在甜点区", fontsize=12, color=NAVY, pad=10)
    ax.grid(alpha=0.25, ls=":")
    ax.set_xlim(-0.06, 1.16)
    ax.set_ylim(min(tr) - 0.04, max(tr) + 0.045)

    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig_expD_curation.png"), dpi=155,
                facecolor="white", bbox_inches="tight")
    print("-> fig_expD_curation.png")
    plt.close(fig)
