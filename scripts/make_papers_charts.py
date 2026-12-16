# -*- coding: utf-8 -*-
"""生成《文献精读与改进方案》PPT（14 页）
数据来源：Wang et al. 2024 (EMNLP) Table 1 / Li et al. UniRAG (ACL 2025) Table 1+2 + 本项目实测 outputs/eval_v2
"""
import os, json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(BASE, "outputs", "ppt_papers")
os.makedirs(FIG, exist_ok=True)

BLUE, GRAY, AMBER, DRED, GREEN = "#1F3A5F", "#5B7C99", "#C08A2E", "#A23B3B", "#3F7D5C"
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False


# ============ 图表 1：Wang 2024 模块消融（Table 1）============
def chart_wang():
    cfg = [("无检索基线", 0.351, 1.27, "#B9C4D0"),
           ("+查询分类", 0.443, 11.71, BLUE),
           ("检索:仅向量", 0.383, 1.44, "#B9C4D0"),
           ("检索:混合BM25+向量", 0.429, 1.45, GRAY),
           ("检索:混合+HyDE", 0.443, 11.71, AMBER),
           ("去掉重排", 0.430, 10.31, "#B9C4D0"),
           ("重排:monoT5", 0.443, 11.71, BLUE),
           ("重排:TILDEv2(高效)", 0.440, 11.26, GRAY),
           ("重排顺序:reverse", 0.446, 11.70, AMBER),
           ("摘要:Recomp", 0.446, 11.70, AMBER),
           ("摘要:LongLLMLingua", 0.426, 16.17, "#B9C4D0")]
    names = [c[0] for c in cfg]; scores = [c[1] for c in cfg]; lat = [c[2] for c in cfg]
    cols = [c[3] for c in cfg]
    fig, ax = plt.subplots(figsize=(9.2, 4.3))
    y = range(len(names))
    ax.barh(list(y), scores, color=cols, height=.62)
    ax.set_yticks(list(y)); ax.set_yticklabels(names, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("RAG 综合得分（5 项任务平均）", fontsize=10)
    ax.set_xlim(0.30, 0.52)
    ax.grid(axis="x", alpha=.25, ls="--")
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    for i, (s, l) in enumerate(zip(scores, lat)):
        ax.text(s + .004, i, f"{s:.3f}   ({l:.1f}s/查询)", va="center", fontsize=8.5, color="#333")
    ax.set_title("Wang et al. 2024：逐模块替换对 RAG 得分与延迟的影响（灰=对照组）",
                 fontsize=11, color=BLUE, pad=10)
    fig.tight_layout()
    p = os.path.join(FIG, "fig_wang.png"); fig.savefig(p, dpi=150); plt.close(fig)
    return p


# ============ 图表 2：UniRAG 主结果（Table 1, Llama-3-8B）============
def chart_unirag():
    ds = ["PopQA", "TriviaQA", "PubHealth", "ARC-C", "TimeQA"]
    data = {
        "零样本(无检索)": [22.8, 68.5, 70.5, 85.1, 50.7],
        "原查询检索":     [44.2, 69.4, 70.6, 85.3, 55.8],
        "查询改写":       [43.5, 69.7, 71.3, 86.1, 56.7],
        "HyDE 假设文档":  [40.5, 73.0, 74.5, 85.8, 55.7],
        "Step-Back 抽象": [42.0, 63.7, 70.2, 85.2, 56.9],
        "UniRAG 自适应":  [49.2, 76.8, 77.5, 90.4, 60.5]}
    cols = ["#C9D2DC", GRAY, "#9FB6CB", "#B0C4D6", "#8FA9C0", AMBER]
    x = range(len(ds)); w = .135
    fig, ax = plt.subplots(figsize=(9.6, 4.1))
    for i, (k, v) in enumerate(data.items()):
        pos = [p + (i - 2.5) * w for p in x]
        ax.bar(pos, v, w, label=k, color=cols[i])
    ax.set_xticks(list(x)); ax.set_xticklabels(ds, fontsize=10)
    ax.set_ylabel("准确率 (%)", fontsize=10); ax.set_ylim(0, 100)
    ax.grid(axis="y", alpha=.25, ls="--")
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.legend(fontsize=8.5, ncol=3, loc="upper left", framealpha=.9)
    # 标注 UniRAG 提升
    for j, (base, uni) in enumerate(zip(data["原查询检索"], data["UniRAG 自适应"])):
        ax.annotate(f"+{uni-base:.1f}", xy=(j, uni), xytext=(j, uni + 3.2),
                    ha="center", fontsize=9, color=DRED, fontweight="bold")
    ax.set_title("Li et al. 2025 (UniRAG)：五种查询增强策略在 5 个知识密集型基准上的对比（生成器 Llama-3-8B）",
                 fontsize=10.5, color=BLUE, pad=10)
    fig.tight_layout()
    p = os.path.join(FIG, "fig_unirag.png"); fig.savefig(p, dpi=150); plt.close(fig)
    return p


# ============ 图表 3：我方检索链路漏斗 ============
def chart_funnel():
    labels = ["检索命中\nHit Rate@5", "召回正确术语\nTerm Recall@5", "答案术语覆盖\n(ft_rag)"]
    vals = [99.2, 39.6, 22.3]
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    bars = ax.bar(labels, vals, color=[GREEN, AMBER, DRED], width=.55)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 2, f"{v:.1f}%",
                ha="center", fontsize=13, fontweight="bold", color="#333")
    ax.set_ylim(0, 118); ax.set_ylabel("百分比 (%)", fontsize=10)
    ax.grid(axis="y", alpha=.25, ls="--")
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.tick_params(axis="x", labelsize=10)
    ax.annotate("找得到段落", xy=(0, 99.2), xytext=(0.42, 108), fontsize=10, color=GREEN)
    ax.annotate("找的不是答案", xy=(1, 39.6), xytext=(1.05, 62), fontsize=10, color=AMBER)
    ax.annotate("没写进答案", xy=(2, 22.3), xytext=(1.62, 40), fontsize=10, color=DRED)
    ax.set_title("我方 RAG 链路的逐级衰减（358 题实测）", fontsize=12, color=BLUE, pad=10)
    fig.tight_layout()
    p = os.path.join(FIG, "fig_funnel.png"); fig.savefig(p, dpi=150); plt.close(fig)
    return p


# ============ 图表 4：我方三组实测总览（对比图）============
def chart_ours():
    with open(os.path.join(BASE, "outputs", "eval_v2", "results.json"), encoding="utf-8") as f:
        res = json.load(f)
    arms = ["base", "ft", "ft_rag"]
    cn = {"base": "基座模型", "ft": "LoRA 微调", "ft_rag": "微调 + RAG"}
    rouge = [res[a]["gen"]["rougeL_f1"] for a in arms]
    cov = [res[a]["gen"]["term_coverage"] * 100 for a in arms]
    acc = [res[a]["mcq_accuracy"] * 100 for a in arms]
    ln = [res[a]["gen"]["avg_len_chars"] for a in arms]
    fig, axes = plt.subplots(1, 4, figsize=(13.6, 3.3))
    sets = [(rouge, "ROUGE-L F1", "{:.1f}"), (cov, "术语覆盖率 (%)", "{:.1f}"),
            (acc, "TCMQA 准确率 (%)", "{:.1f}"), (ln, "平均回答长度 (字)", "{:.0f}")]
    for ax, (v, name, fmt) in zip(axes, sets):
        cols = [GRAY, BLUE, AMBER]
        ax.bar([cn[a] for a in arms], v, color=cols)
        for i, x in enumerate(v):
            ax.text(i, x, fmt.format(x), ha="center", va="bottom", fontsize=9.5)
        ax.set_title(name, fontsize=11, color=BLUE)
        ax.grid(axis="y", alpha=.25, ls="--")
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        ax.tick_params(axis="x", labelsize=8.5)
    fig.suptitle("本项目三组实测对照（358 题开放问答 + 800 题 TCMQA 选择题）",
                 fontsize=12, color=BLUE, y=1.03)
    fig.tight_layout()
    p = os.path.join(FIG, "fig_ours.png"); fig.savefig(p, dpi=150, bbox_inches="tight"); plt.close(fig)
    return p


if __name__ == "__main__":
    for fn in (chart_wang, chart_unirag, chart_funnel, chart_ours):
        print("->", fn())
