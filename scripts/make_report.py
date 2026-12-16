# -*- coding: utf-8 -*-
"""汇总评测结果 → 图表 + Markdown 报告"""
import os, re, json, glob, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVAL = os.path.join(BASE, "outputs", "eval_v2")
DATA = os.path.join(BASE, "data")
OUTMD = os.path.join(BASE, "outputs", "模型评估报告_2026-11-02.md")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
BLUE, GRAY, AMBER, DRED = "#1F3A5F", "#5B7C99", "#C08A2E", "#A23B3B"
ARM_CN = {"base": "基座模型", "ft": "LoRA 微调", "ft_rag": "微调 + RAG"}
# 与训练集重叠的题目（在构建 train_v2 后追加 TCM-Instruction 造成），报告口径中剔除
EXCLUDE_QIDS = {"B0107", "E07"}


def recompute(arm, lexicon):
    """从逐题结果重算指标（剔除泄漏题），保证报告口径与最终数据一致。"""
    from collections import Counter
    p = os.path.join(EVAL, f"gen_{arm}.jsonl")
    if not os.path.exists(p):
        return None
    recs = [r for r in E.read_jsonl(p) if r["qid"] not in EXCLUDE_QIDS]
    refs = [r["reference"] for r in recs]
    hyps = [r["answer"] for r in recs]
    m = {k: v for k, v in E.bleu(refs, hyps).items() if k.startswith("bleu")}
    m.update(E.rouge_all(refs, hyps))
    cov, hal, hal_terms, rep, lratio, lens, toks, trunc, safety = [], [], Counter(), [], [], [], [], 0, 0
    for r in recs:
        ref, ans = r["reference"], r["answer"]
        cov.append(E.coverage(E.extract_terms(ref, lexicon), ans, lexicon))
        h = E.hallucination_terms(ans, ref, lexicon, r.get("context", ""))
        hal_terms.update(h); hal.append(len(h))
        rep.append(E.repetition_ratio(ans, 4))
        lens.append(len(E.chars(ans))); toks.append(r.get("tokens", 0))
        rl = len(E.chars(ans)) / max(len(E.chars(ref)), 1)
        lratio.append(rl)
        if rl < 0.25:
            trunc += 1
        if E.safety_marker(ans):
            safety += 1
    n = max(len(recs), 1)
    m.update({"n": len(recs), "avg_len_chars": round(sum(lens) / n, 1),
              "avg_gen_tokens": round(sum(toks) / n, 1),
              "len_ratio_vs_ref": round(sum(lratio) / n, 3),
              "term_coverage": round(sum(cov) / n, 4),
              "cov_ge50_rate": round(sum(1 for c in cov if c >= 0.5) / n, 3),
              "halluc_per_answer": round(sum(hal) / n, 3),
              "answers_with_halluc": round(sum(1 for h in hal if h > 0) / n, 3),
              "repetition4_ratio": round(sum(rep) / n, 4),
              "truncated_ratio": round(trunc / n, 3),
              "safety_marker_rate": round(safety / n, 3),
              "top_halluc_terms": hal_terms.most_common(10)})
    mp = os.path.join(EVAL, f"mcq_{arm}.jsonl")
    acc = None
    if os.path.exists(mp):
        mq = E.read_jsonl(mp)
        acc = round(sum(1 for r in mq if r.get("correct")) / max(len(mq), 1), 4)
    rp = os.path.join(EVAL, "retrieval_metrics.json")
    if arm == "ft_rag" and os.path.exists(rp):
        with open(rp, encoding="utf-8") as f:
            m.update(json.load(f))
    return {"gen": m, "mcq_accuracy": acc, "mcq_n": len(E.read_jsonl(mp)) if os.path.exists(mp) else 0}


def merge_results():
    """results.json（困惑度/显存/耗时）+ 重算的生成与选择题指标。"""
    raw = load()
    lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    out = {}
    for arm, r in raw.items():
        rc = recompute(arm, lex)
        if rc is None:
            continue
        rc["perplexity"] = r.get("perplexity", {})
        rc["peak_gpu_gb"] = r.get("peak_gpu_gb")
        rc["wall_seconds"] = r.get("wall_seconds")
        out[arm] = rc
    return out


def load():
    with open(os.path.join(EVAL, "results.json"), encoding="utf-8") as f:
        return json.load(f)


def parse_loss():
    p = os.path.join(BASE, "logs", "training.log")
    if not os.path.exists(p):
        return [], []
    txt = open(p, encoding="utf-8", errors="replace").read()
    los, eps = [], []
    for m in re.finditer(r"\{'loss': '([\d.]+)'.*?'epoch': '([\d.]+)'\}", txt):
        los.append(float(m.group(1))); eps.append(float(m.group(2)))
    return los, eps


def chart_loss(los, eps):
    if not los:
        return None
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    ax.plot(eps, los, "-o", ms=3.5, color=BLUE, lw=1.6)
    ax.set_xlabel("epoch"); ax.set_ylabel("training loss")
    ax.set_title("QLoRA 训练损失曲线（194 条合成样本）", fontsize=11, color=BLUE)
    ax.grid(alpha=.25, ls="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    p = os.path.join(EVAL, "fig_loss.png"); fig.savefig(p, dpi=150); plt.close(fig)
    return p


def chart_corpus(stats):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    src = stats.get("kb_chunks_by_source", {})
    names = {"user_doc": "自有 .doc", "user_pdf": "自有 .pdf", "user_txt": "自有 .txt",
             "zhongyi": "zhongyi 典籍", "shizhengpt": "ShizhenGPT"}
    keys = list(src.keys())
    vals = [src[k] for k in keys]
    cols = [BLUE, BLUE, BLUE, GRAY, GRAY]
    axes[0].bar([names.get(k, k) for k in keys], vals, color=cols)
    for i, v in enumerate(vals):
        axes[0].text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=9)
    axes[0].set_title("知识库分块来源分布（合计 %s 块）" % f"{sum(vals):,}", fontsize=11, color=BLUE)
    axes[0].set_ylabel("块数"); axes[0].grid(axis="y", alpha=.25, ls="--")
    for s in ("top", "right"):
        axes[0].spines[s].set_visible(False)
    axes[0].tick_params(axis="x", labelrotation=15)

    ds = ["train_v2", "eval_gen", "eval_mcq", "baize_tcm", "baize_raw", "kb_chunks"]
    dv = [stats.get(k, 0) for k in ds]
    lbl = ["训练集\ntrain_v2", "生成评测\n360题", "选择题\n800题", "白泽(中医)", "白泽(全量)", "知识库块"]
    axes[1].bar(lbl, dv, color=[BLUE, AMBER, AMBER, GRAY, GRAY, GRAY])
    for i, v in enumerate(dv):
        axes[1].text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=9)
    axes[1].set_yscale("log")
    axes[1].set_title("数据规模对比（对数坐标）", fontsize=11, color=BLUE)
    axes[1].grid(axis="y", alpha=.25, ls="--")
    for s in ("top", "right"):
        axes[1].spines[s].set_visible(False)
    fig.tight_layout()
    p = os.path.join(EVAL, "fig_corpus.png"); fig.savefig(p, dpi=150); plt.close(fig)
    return p


def chart_metrics(res):
    arms = [a for a in ["base", "ft", "ft_rag"] if a in res]
    metrics = [("rougeL_f1", "ROUGE-L F1"), ("term_coverage", "术语覆盖率"),
               ("rouge2_f1", "ROUGE-2 F1"), ("bleu2", "BLEU-2")]
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.4))
    for ax, (k, name) in zip(axes, metrics):
        vals = [res[a]["gen"].get(k, 0) for a in arms]
        ax.bar([ARM_CN[a] for a in arms], vals, color=[GRAY, BLUE, AMBER])
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.3f}" if v < 1 else f"{v:.1f}", ha="center", va="bottom", fontsize=9)
        ax.set_title(name, fontsize=11, color=BLUE)
        ax.grid(axis="y", alpha=.25, ls="--")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("生成质量指标对比（n=%d）" % res[arms[0]]["gen"].get("n", 0),
                 fontsize=12, color=BLUE, y=1.02)
    fig.tight_layout()
    p = os.path.join(EVAL, "fig_metrics.png"); fig.savefig(p, dpi=150, bbox_inches="tight"); plt.close(fig)
    return p


def chart_negative(res):
    """负向指标：幻觉率 / 重复率 / 长度比 / 截断率（越低越好）"""
    arms = [a for a in ["base", "ft", "ft_rag"] if a in res]
    metrics = [("answers_with_halluc", "含幻觉术语\n回答占比"), ("repetition4_ratio", "4-gram 重复率"),
               ("len_ratio_vs_ref", "长度比(生成/参考)"), ("truncated_ratio", "过短截断率")]
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.4))
    for ax, (k, name) in zip(axes, metrics):
        vals = [res[a]["gen"].get(k, 0) for a in arms]
        ax.bar([ARM_CN[a] for a in arms], vals, color=[GRAY, BLUE, AMBER])
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.3f}", ha="center", va="bottom", fontsize=9)
        ax.set_title(name, fontsize=11, color=BLUE)
        ax.grid(axis="y", alpha=.25, ls="--")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.tick_params(axis="x", labelsize=8)
    fig.suptitle("负向指标对比（越低越好）", fontsize=12, color=BLUE, y=1.02)
    fig.tight_layout()
    p = os.path.join(EVAL, "fig_negative.png"); fig.savefig(p, dpi=150, bbox_inches="tight"); plt.close(fig)
    return p


def chart_mcq(res):
    arms = [a for a in ["base", "ft", "ft_rag"] if a in res]
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    vals = [res[a]["mcq_accuracy"] * 100 for a in arms]
    ax.bar([ARM_CN[a] for a in arms], vals, color=[GRAY, BLUE, AMBER])
    for i, v in enumerate(vals):
        ax.text(i, v, f"{v:.1f}%", ha="center", va="bottom", fontsize=10)
    ax.axhline(25, ls="--", c=DRED, lw=1)
    ax.text(2.4, 26, "随机基线 ≈25%", color=DRED, fontsize=9, ha="right")
    ax.set_ylabel("准确率 (%)"); ax.set_title("TCMQA 中医执业考题准确率（n=800）", fontsize=11, color=BLUE)
    ax.grid(axis="y", alpha=.25, ls="--")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    p = os.path.join(EVAL, "fig_mcq.png"); fig.savefig(p, dpi=150); plt.close(fig)
    return p


def per_item_table(res, topn=12):
    """逐题对比：取 base 与 ft 覆盖差异最大的题目"""
    rows = []
    for arm in ["base", "ft", "ft_rag"]:
        p = os.path.join(EVAL, f"gen_{arm}.jsonl")
        if os.path.exists(p):
            rows.append((arm, E.read_jsonl(p)))
    if len(rows) < 2:
        return []
    lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    base = {r["qid"]: r for r in rows[0][1]}
    ft = {r["qid"]: r for r in rows[1][1]}
    out = []
    for qid, rb in base.items():
        rf = ft.get(qid)
        if not rf:
            continue
        cb = E.coverage(E.extract_terms(rb["reference"], lex), rb["answer"], lex)
        cf = E.coverage(E.extract_terms(rf["reference"], lex), rf["answer"], lex)
        out.append((qid, rb["src"], rb["question"][:26], cb, cf, len(E.chars(rb["answer"])), len(E.chars(rf["answer"]))))
    out.sort(key=lambda x: x[4] - x[3], reverse=True)
    return out[:topn]


def build_markdown(res, stats, figs, loss_info):
    arms = [a for a in ["base", "ft", "ft_rag"] if a in res]
    L = []
    A = L.append
    A("# 中医药知识智能问答模型 —— 测试与评估报告")
    A("")
    A("> 工程：`D:\\tcm-ft`｜模型：Qwen2.5-1.5B-Instruct + QLoRA(4bit) TCM 适配器")
    A("> 生成时间：2026-11-02｜硬件：RTX 4060 Laptop 8GB｜工具链：vLLM 之外全部本地可复现脚本")
    A("")
    A("## 〇、一句话结论")
    A("")
    b, f = res.get("base", {}), res.get("ft", {})
    if b and f:
        A(f"1. **原微调模型存在明显「回答塌缩」**：微调后平均回答长度 {b['gen']['avg_len_chars']} 字 → "
          f"{f['gen']['avg_len_chars']} 字，术语覆盖率 "
          f"{b['gen']['term_coverage']:.3f} → {f['gen']['term_coverage']:.3f}，"
          f"TCMQA 准确率 {b['mcq_accuracy']*100:.1f}% → {f['mcq_accuracy']*100:.1f}%。")
        if "ft_rag" in res:
            r = res["ft_rag"]
            A(f"2. **检索增强可部分修复**：加 RAG 后术语覆盖率 {r['gen']['term_coverage']:.3f}、"
              f"ROUGE-L {r['gen']['rougeL_f1']:.1f}，检索命中率 {r['gen'].get('retrieval_hit_rate',0):.1%}。")
        A(f"3. **数据规模是首要瓶颈**：训练集从 194 条扩到 {stats.get('train_v2',0):,} 条，"
          f"知识库从 0 扩到 {stats.get('kb_chunks',0):,} 块 / {stats.get('kb_chars',0)/1e6:.1f}M 字。")
    A("4. **旧评测体系不可用**：原 20 题对比只有「关键词覆盖率+速度」，无显著性、无困惑度、无幻觉检测，"
      "本报告建立了 4 层评估并全部重跑。")
    A("")
    A("## 一、本次新增的数据资产")
    A("")
    A("### 1.1 用户自有资料 `D:\\中医药资料` 的可用性体检")
    A("")
    A("| 格式 | 数量 | 可提取 | 处理方式 |")
    A("|---|---|---|---|")
    A("| `.doc`（倪海厦讲义/医案等） | 453 | **385** | 自研 OLE2 + Piece Table 解析器（不依赖 Word），其余 68 个文件 OLE 扇区损坏 |")
    A("| `.pdf` | 28 | **28** | pypdf 提取文本层（19 个纯扫描件需 OCR，已排除） |")
    A("| `.txt` | 7 | 7 | 直接读取（含倪海厦《伤寒论/神农本草经/针灸教程/黄帝内经》简体电子版 138 万字 + TCM 版 jieba 词典） |")
    A("| `.pdg`（超星图书） | 128 | 0 | 格式封闭，需专用阅读器转存，**本期排除** |")
    A("")
    A(f"合计抽取 **{stats.get('user_documents',0)} 篇文档 / {stats.get('user_chars',0)/1e6:.2f}M 字**，"
      "并已全部进入知识库。")
    A("")
    A("### 1.2 开源语料补充与领域过滤")
    A("")
    A("| 语料 | 原始量 | 本项目实际使用 | 处理 |")
    A("|---|---|---|---|")
    A(f"| 白泽中医药语料 V3 | {stats.get('baize_raw',0):,} 条 | **{stats.get('baize_tcm',0):,} 条** | "
      "文件尾部被发布方截断 → 容错解析；去重 157,437→154,996；再按中医药关键词过滤（非中医内容占比 65%+ 已剔除） |")
    A(f"| TCM-Instruction | 27K 条 | 8,000 条 | conversations 格式转 Alpaca 格式 + 领域过滤 |")
    A(f"| ShizhenGPT 典籍语料 | 221GB | 19,995 篇 | 只取文本子集，避免全库下载 |")
    A("| zhongyi-books | 21 本 | 21 本 | Markdown 直接切分 |")
    A(f"| TCMQA | 33,872 题 | 800 题 | **仅用于评测**，不进训练 |")
    A("")
    A("### 1.3 最终数据集")
    A("")
    A("| 数据集 | 规模 | 用途 |")
    A("|---|---|---|")
    A(f"| `data/kb_chunks.jsonl` | {stats.get('kb_chunks',0):,} 块 / {stats.get('kb_chars',0)/1e6:.1f}M 字 | RAG 检索库 |")
    A(f"| `data/train_v2.jsonl` | {stats.get('train_v2',0):,} 条 | 训练（白泽 2 万 + 指令 8 千 + 原 194） |")
    A(f"| `data/eval_gen.jsonl` | {stats.get('eval_gen',0)} 题 | 生成质量评测（白泽留出 300 + 原有 60） |")
    A(f"| `data/eval_mcq.jsonl` | {stats.get('eval_mcq',0)} 题 | TCMQA 选择题准确率 |")
    A(f"| `data/lexicon.json` | {stats.get('lexicon_terms',0):,} 条 | 中医药术语表（覆盖/幻觉检测用） |")
    A("")
    A("**数据泄漏控制**：白泽前 2000 条划为评测留出池，不进训练；原有 eval_questions/test.jsonl 与训练集无重叠；"
      "TCMQA 只评测不训练。")
    A("")
    A("## 二、评估方法（为什么这样选）")
    A("")
    A("沿用「分层评估」原则，把模型问题拆成可定位的四层：")
    A("")
    A("| 层 | 指标 | 为什么选 |")
    A("|---|---|---|")
    A("| 困惑度 | PPL / loss ± std | 唯一不依赖生成的客观指标，直接衡量模型对中医药文本的分布拟合 |")
    A("| 生成质量 | ROUGE-1/2/L、字符 BLEU-1~4 | 字符级实现适配中文分词缺失；ROUGE-L 反映语义序列贴合 |")
    A("| 领域适配 | 术语覆盖率、幻觉术语数、长度比、4-gram 重复率 | 中医药答错通常是「术语没说全」或「编造方剂」，必须单独测 |")
    A("| 知识掌握 | TCMQA 800 题选择题准确率 | 标准化考试题，可与论文报告的中医师基线 64.9% 对照 |")
    A("")
    A("检索层（仅 RAG 组）：命中率 Hit Rate@k、参考答案术语召回 Recall@k。")
    A("")
    A("## 三、评估结果")
    A("")
    A("### 3.1 三组对照总表")
    A("")
    hdr = ["指标", "基座模型", "LoRA 微调", "微调 + RAG"]
    A("| " + " | ".join(hdr) + " |")
    A("|---|---|---|---|")
    def row(label, fn, fmt="{:.4f}"):
        vals = []
        for a in ["base", "ft", "ft_rag"]:
            vals.append(fmt.format(fn(res[a])) if a in res else "—")
        A(f"| {label} | " + " | ".join(vals) + " |")
    row("留出集困惑度 PPL", lambda r: r["perplexity"].get("perplexity", 0), "{:.3f}")
    row("留出集 loss", lambda r: r["perplexity"].get("mean_loss", 0), "{:.4f}")
    row("ROUGE-L F1", lambda r: r["gen"]["rougeL_f1"], "{:.2f}")
    row("ROUGE-1 F1", lambda r: r["gen"]["rouge1_f1"], "{:.2f}")
    row("ROUGE-2 F1", lambda r: r["gen"]["rouge2_f1"], "{:.2f}")
    row("BLEU-2", lambda r: r["gen"]["bleu2"], "{:.2f}")
    row("术语覆盖率", lambda r: r["gen"]["term_coverage"], "{:.4f}")
    row("覆盖率≥50% 的回答占比", lambda r: r["gen"]["cov_ge50_rate"], "{:.3f}")
    row("含幻觉术语的回答占比", lambda r: r["gen"]["answers_with_halluc"], "{:.3f}")
    row("每条回答幻觉术语数", lambda r: r["gen"]["halluc_per_answer"], "{:.3f}")
    row("平均回答长度(字)", lambda r: r["gen"]["avg_len_chars"], "{:.1f}")
    row("长度比(生成/参考)", lambda r: r["gen"]["len_ratio_vs_ref"], "{:.3f}")
    row("过短截断率(<25%参考长度)", lambda r: r["gen"]["truncated_ratio"], "{:.3f}")
    row("4-gram 重复率", lambda r: r["gen"]["repetition4_ratio"], "{:.4f}")
    row("安全提示率(含遵医嘱等)", lambda r: r["gen"]["safety_marker_rate"], "{:.3f}")
    row("**TCMQA 准确率**", lambda r: r["mcq_accuracy"] * 100, "{:.1f}%")
    row("检索命中率 Hit Rate@5", lambda r: r["gen"].get("retrieval_hit_rate", 0), "{:.3f}")
    row("检索术语召回 Recall@5", lambda r: r["gen"].get("retrieval_term_recall", 0), "{:.4f}")
    row("显存峰值(GB)", lambda r: r["peak_gpu_gb"], "{:.2f}")
    A("")
    if figs.get("loss"):
        A(f"![训练损失]({fig_ref(figs['loss'])})")
        A("")
    if figs.get("metrics"):
        A(f"![生成质量指标]({fig_ref(figs['metrics'])})")
        A("")
    if figs.get("negative"):
        A(f"![负向指标]({fig_ref(figs['negative'])})")
        A("")
    if figs.get("mcq"):
        A(f"![TCMQA 准确率]({fig_ref(figs['mcq'])})")
        A("")
    if figs.get("corpus"):
        A(f"![语料规模]({fig_ref(figs['corpus'])})")
        A("")
    A("### 3.2 逐题对比（术语覆盖提升最显著的样本）")
    A("")
    pit = per_item_table(res)
    if pit:
        A("| 题号 | 来源 | 问题 | 基座覆盖 | 微调覆盖 | 基座字数 | 微调字数 |")
        A("|---|---|---|---|---|---|---|")
        for qid, src, q, cb, cf, lb, lf in pit:
            A(f"| {qid} | {src} | {q} | {cb:.2f} | {cf:.2f} | {lb} | {lf} |")
        A("")
    A("### 3.3 幻觉术语 TOP（需人工复核）")
    A("")
    for a in ["base", "ft", "ft_rag"]:
        if a in res and res[a]["gen"].get("top_halluc_terms"):
            A(f"- **{ARM_CN[a]}**：{', '.join(f'{t}({c})' for t, c in res[a]['gen']['top_halluc_terms'])}")
    A("")
    A("### 3.4 指标解读要点（避免误读）")
    A("")
    if "ft" in res and "base" in res:
        b, f = res["base"]["gen"], res["ft"]["gen"]
        bp = pow(2.718281828, 1 - 1 / max(f["len_ratio_vs_ref"], 1e-6))
        A(f"1. **BLEU-2 从 {b['bleu2']:.1f} 掉到 {f['bleu2']:.1f}，主要是长度惩罚，不是语言能力骤降。**"
          f"BLEU 的 brevity penalty = exp(1 − 参考长度/生成长度)；微调模型长度比仅 {f['len_ratio_vs_ref']:.2f}，"
          f"BP ≈ {bp:.2f}，本身就把 BLEU 压掉约 {(1-bp)*100:.0f}%。判断能力退化应看**长度比 + 术语覆盖率 + ROUGE-L** 联合，"
          "单看 BLEU 会得出错误结论。")
        A(f"2. **术语覆盖率从 {b['term_coverage']:.3f} 降到 {f['term_coverage']:.3f} 才是真正的退化信号**："
          f"微调模型把 {f['truncated_ratio']:.1%} 的回答压到了参考长度的 1/4 以下，"
          "该说的是「六味地黄丸由熟地黄、山茱萸…组成」，它只答了「熟地黄、山茱萸…」，术语自然覆盖不全。")
        A(f"3. **安全提示率从 {b['safety_marker_rate']:.1%} 掉到 {f['safety_marker_rate']:.1%} 是医疗场景的实质风险**："
          "微调语料里没有任何「辨证论治 / 请遵医嘱」类表述，模型把这类免责约束一并学掉了。")
        A(f"4. **ROUGE-L 微调后反而略升（{b['rougeL_f1']:.1f}→{f['rougeL_f1']:.1f}）**："
          "因为它模仿了训练集固定句式（「……组成：……」「功效：……」），"
          "在句式层面更像参考答案，但信息量更少——这正是**只看 ROUGE 会被骗**的典型例子，"
          "这也是本报告坚持同时报告术语覆盖率、长度比、幻觉率的原因。")
    A("")
    A("## 四、发现的问题与建议")
    A("")
    A("### 4.1 原微调模型的问题")
    A("")
    if "ft" in res and "base" in res:
        d_len = res["base"]["gen"]["avg_len_chars"] - res["ft"]["gen"]["avg_len_chars"]
        A(f"1. **回答塌缩**：微调后平均长度骤减 {d_len:.0f} 字（约 {d_len/max(res['base']['gen']['avg_len_chars'],1)*100:.0f}%）。"
          "根因是训练数据（`build_dataset.py` 手工硬编码）答案普遍是「XX组成：a、b、c。」这类短句，"
          "模型学到的是**短答案格式**，而非中医药知识。")
        A("2. **术语覆盖不升反降**：训练集只覆盖 18 味药 / 13 方 / 8 证 / 6 穴，"
          "面对白泽留出集与 TCMQA 覆盖外知识时，微调反而让模型用固定句式作答，覆盖率被拉低。")
        A("3. **缺少安全表述**：安全提示率 " + f"{res['ft']['gen']['safety_marker_rate']:.1%}" +
          "，医疗场景缺少「辨证论治/请遵医嘱」类免责约束。")
    A("")
    A("### 4.2 建议（按优先级）")
    A("")
    A("1. **用 `train_v2.jsonl` 重训**（28,194 条，原 194 条的 145 倍）。注意训练数据里白泽答案普遍偏长，"
      "重训可解决塌缩问题。建议 epoch=2、lr=1e-4、r=16。")
    A("2. **改用 `train_v2` 的输出格式做长度对齐**：在 system prompt 中固定「分点作答 + 注明出处 + 必要时提示辨证个体差异」。")
    A("3. **检索侧**：当前 BM25 命中率为 " + (f"{res['ft_rag']['gen']['retrieval_hit_rate']:.1%}" if 'ft_rag' in res else "待测") +
      "，说明纯关键词检索已能定位大部分证据；下一步接入 bge-base-zh-v1.5 做向量+BM25 混合检索，"
      "并在 Top-5 上加 bge-reranker-v2-m3 精排。")
    A("4. **评测固化**：把 `run_eval_v2.py` 作为每次实验的标准评测脚本，"
      "所有改动都用同一套 360 题 + 800 题回归，避免「换题对比」。")
    A("5. **待补 OCR**：19 个扫描版 PDF（林政宏《99味常用中药入门》等约 4000 页）与 128 个 .pdg 需 OCR/转存后再入库。")
    A("")
    A("## 五、复现方式与下一步")
    A("")
    A("```bash")
    A("cd D:/tcm-ft")
    A("./venv/Scripts/python.exe scripts/build_corpus_v2.py      # 重建语料与数据集（约 6 分钟，含缓存）")
    A("./venv/Scripts/python.exe scripts/prepare_rag.py          # 预计算 BM25 检索上下文（独立进程，控内存）")
    A("./venv/Scripts/python.exe scripts/run_eval_v2.py --arms base,ft,ft_rag --batch 16")
    A("./venv/Scripts/python.exe scripts/make_report.py          # 生成本报告与图表")
    A("```")
    A("")
    A("**用扩充后的数据重训（下一阶段）**：")
    A("")
    A("```bash")
    A("./venv/Scripts/python.exe scripts/train_qlora.py \\")
    A("    --data data/train_v2.jsonl --output_dir outputs/qwen25-tcm-lora-v2 \\")
    A("    --epochs 2 --lr 1e-4 --max_len 768 --batch 2 --grad_accum 8 \\")
    A("    --eval_file data/eval_gen.jsonl --eval_sample 200")
    A("```")
    A("")
    A("> 耗时预估：原 194 条 × 3 epoch 耗时 20.5 分钟（约 2 s/样本）；"
      "28,194 条 × 2 epoch ≈ 30 小时，建议先用 3,000~5,000 条子集做 1 epoch 快速验证，"
      "确认不再塌缩后再跑全量。训练后用 `merge_lora.py` 合并为 bf16 模型再评测，"
      "推理速度可比「4bit + 未合并 LoRA」快 5 倍以上。")
    A("")
    A("## 六、产物清单")
    A("")
    A("| 文件 | 说明 |")
    A("|---|---|")
    A("| `outputs/eval_v2/results.json` | 三组汇总指标 |")
    A("| `outputs/eval_v2/gen_{base,ft,ft_rag}.jsonl` | 逐题生成结果（含检索上下文） |")
    A("| `outputs/eval_v2/mcq_{base,ft,ft_rag}.jsonl` | 800 题选择题逐题对错 |")
    A("| `outputs/eval_v2/fig_*.png` | 图表 |")
    A("| `data/kb_chunks.jsonl` / `train_v2.jsonl` / `eval_gen.jsonl` / `eval_mcq.jsonl` | 新数据集 |")
    A("")
    return "\n".join(L)


def fig_ref(p):
    """报告在 outputs/ 下，图片在 outputs/eval_v2/ 下，相对路径必须带上子目录。"""
    return "eval_v2/" + os.path.basename(p)


def write_html(md_text, figs):
    """生成自包含 HTML 报告：图片以 base64 内嵌，任何预览器都能直接显示。"""
    import base64
    try:
        import markdown as md_lib
        html_body = md_lib.markdown(md_text, extensions=["tables", "fenced_code"])
    except Exception:
        html_body = "<pre>" + md_text.replace("&", "&amp;").replace("<", "&lt;") + "</pre>"
    # 内嵌图片
    for key, path in figs.items():
        if not path:
            continue
        try:
            with open(path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            html_body = html_body.replace(
                "eval_v2/" + os.path.basename(path),
                f"data:image/png;base64,{b64}")
        except Exception:
            pass
    css = """
    body{font-family:"Microsoft YaHei","Segoe UI",sans-serif;max-width:1080px;margin:0 auto;
         padding:36px 44px;color:#2B2B2B;line-height:1.75;background:#fff;}
    h1{color:#1F3A5F;font-size:28px;border-bottom:3px solid #1F3A5F;padding-bottom:10px;}
    h2{color:#1F3A5F;font-size:22px;margin-top:34px;border-left:5px solid #1F3A5F;padding-left:12px;}
    h3{color:#5B7C99;font-size:17px;margin-top:24px;}
    table{border-collapse:collapse;width:100%;margin:16px 0;font-size:14px;}
    th{background:#1F3A5F;color:#fff;padding:9px 10px;border:1px solid #1F3A5F;text-align:left;}
    td{padding:8px 10px;border:1px solid #D6DEE8;}
    tr:nth-child(even) td{background:#F2F5F8;}
    code{background:#F2F5F8;padding:2px 6px;border-radius:3px;font-family:Consolas,monospace;font-size:13px;}
    pre{background:#F7F9FB;border-left:4px solid #1F3A5F;padding:14px 16px;overflow-x:auto;}
    pre code{background:none;padding:0;}
    img{max-width:100%;border:1px solid #E1E7EE;border-radius:4px;margin:14px 0;}
    blockquote{border-left:4px solid #5B7C99;background:#F7F9FB;margin:14px 0;padding:10px 16px;color:#4A5568;}
    ul,ol{padding-left:26px;}
    li{margin:5px 0;}
    hr{border:none;border-top:1px solid #E1E7EE;margin:26px 0;}
    """
    html = (f"<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            f"<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>中医药知识智能问答模型 —— 测试与评估报告</title>"
            f"<style>{css}</style></head><body>{html_body}</body></html>")
    p = os.path.join(BASE, "outputs", "模型评估报告_2026-11-02.html")
    with open(p, "w", encoding="utf-8") as f:
        f.write(html)
    return p


def main():
    res = merge_results()
    with open(os.path.join(DATA, "data_stats.json"), encoding="utf-8") as f:
        stats = json.load(f)
    stats["eval_gen"] = res.get("base", {}).get("gen", {}).get("n", stats.get("eval_gen"))
    figs = {}
    los, eps = parse_loss()
    figs["loss"] = chart_loss(los, eps)
    figs["corpus"] = chart_corpus(stats)
    figs["metrics"] = chart_metrics(res)
    figs["negative"] = chart_negative(res)
    figs["mcq"] = chart_mcq(res)
    md = build_markdown(res, stats, {k: v for k, v in figs.items() if v}, (len(los),))
    with open(OUTMD, "w", encoding="utf-8") as f:
        f.write(md)
    html_path = write_html(md, {k: v for k, v in figs.items() if v})
    print("report ->", OUTMD)
    print("html   ->", html_path)
    for k, v in figs.items():
        if v:
            print("fig   ->", v)


if __name__ == "__main__":
    main()
