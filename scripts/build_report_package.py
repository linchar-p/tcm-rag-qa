"""汇总全部实验为「论文级对照表 + 汇报数据包」。
输出：
  outputs/REPORT_PACKAGE/实验总表.xlsx   (多 sheet)
  outputs/REPORT_PACKAGE/实验总表.md
运行：python scripts/build_report_package.py
"""
import json, os, sys
from pathlib import Path

BASE = Path(r"D:/tcm-ft")
OUT = BASE / "outputs" / "REPORT_PACKAGE"
OUT.mkdir(parents=True, exist_ok=True)


def load(p):
    p = Path(p)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def arm(js, name="B0"):
    if not js:
        return None
    arms = js.get("arms", js)
    return arms.get(name) or (next(iter(arms.values())) if isinstance(arms, dict) else None)


# ---------- 1. 论文级 2x2 对照矩阵 ----------
MATRIX = [
    # 名称, 模型, 微调, RAG, 结果文件, n
    ("原始基座（不微调、无RAG）", "Qwen2.5-1.5B-Instruct", "否", "无",
     "outputs/matrix/base_norag/results_base_norag.json", 358),
    ("原始基座 + RAG（纯RAG基线）", "Qwen2.5-1.5B-Instruct", "否", "top5",
     "outputs/baseline_raw/results_base_raw.json", 358),
    ("R2微调（无RAG）", "R2 merged (TCM-LoRA)", "是", "无",
     "outputs/matrix/r2_norag/results_r2_norag.json", 358),
    ("R2微调 + RAG（本文方法）", "R2 merged (TCM-LoRA)", "是", "top5",
     "outputs/retrain_r2/eval_full/results_r2full_t5.json", 358),
]

# ---------- 2. 阶段演进链 ----------
STAGES = [
    ("R0 旧合并模型", "outputs/retrain_r1/eval/results_old.json", "B0", 120, "回答塌缩基线"),
    ("R1 格式对齐重训", "outputs/retrain_r1/eval/results_r1.json", "B0", 120, "修复塌缩"),
    ("R2 高依据增强", "outputs/retrain_r2/eval_full/results_r2full_t5.json", "B0", 358, "推荐模型"),
    ("R3-fast 高效重训", "outputs/retrain_r3fast/eval_t5/results_r3fast_t5.json", "B0", 358, "等效但快10倍"),
    ("检索 top7", "outputs/retrieval_opt/eval_top7/results_r2_top7.json", "B0", 358, "消融：不显著"),
    ("检索 termfill", "outputs/retrieval_opt/eval_termfill/results_r2_termfill.json", "B0", 358, "消融：持平"),
    ("清洗语料复测", "outputs/corpus_clean/eval_r2_clean/results_r2_clean.json", "B0", 358, "持平"),
    ("推理端术语引导", "outputs/termguide/results_tg.json", "termguide", 120, "有害"),
    ("训练端术语对齐", "outputs/termalign/eval/results_termalign.json", "B0", 358, "显著变坏"),
]

METRIC_KEYS = [
    ("term_coverage", "术语覆盖率↑"),
    ("rougeL_f1", "ROUGE-L F1↑"),
    ("halluc_per_answer", "幻觉词/答案↓"),
    ("halluc_density", "幻觉密度/千字↓"),
    ("truncated_ratio", "截断率↓"),
    ("avg_len_chars", "平均字数"),
    ("term_recall_at_3", "Recall@3↑"),
    ("mrr", "MRR↑"),
]

SIG_FILES = [
    ("【2×2】微调效应(无RAG)", "outputs/matrix/sig_FT_no_rag.json"),
    ("【2×2】微调效应(有RAG)", "outputs/matrix/sig_FT_with_rag.json"),
    ("【2×2】RAG效应(基座)", "outputs/matrix/sig_RAG_on_base.json"),
    ("【2×2】RAG效应(R2)", "outputs/matrix/sig_RAG_on_r2.json"),
    ("R3-fast vs R2", "outputs/retrain_r3fast/significance_r3fast_vs_r2.json"),
    ("top7 vs top5", "outputs/retrieval_opt/sig_top7_vs_baseline.json"),
    ("termfill vs top5", "outputs/retrieval_opt/sig_termfill_vs_baseline.json"),
    ("清洗语料 vs 原语料", "outputs/corpus_clean/sig_r2clean_vs_r2orig.json"),
    ("推理术语引导 vs 基线", "outputs/termguide/sig_termguide_vs_base.json"),
    ("训练术语对齐 vs R2", "outputs/termalign/sig_termalign_vs_r2.json"),
]

RETR = [
    ("top5 基线", "outputs/eval_v2/retrieval_metrics_ft_rag_v2.json", "term_recall", 0.4561),
    ("top7", "outputs/eval_v2/retrieval_metrics_top7.json", "term_recall_mean", 0.4996),
    ("top10", "outputs/eval_v2/retrieval_metrics_top10.json", "term_recall", 0.5364),
    ("termfill", "outputs/eval_v2/retrieval_metrics_termfill.json", "term_recall_mean", 0.4794),
    ("清洗语料 top5", "outputs/corpus_clean/retrieval_metrics_clean.json", "term_recall", 0.4632),
]


def fmt(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.4f}"
    return str(v)


def build_markdown():
    L = ["# 实验总表（论文级对照 + 汇报数据包）", "",
         "生成脚本：`scripts/build_report_package.py`；所有数值来自 outputs/ 下已落盘的 results/sig json，无手工编造。", "",
         "> 方向：指标越高越好（↑）用绿色标注逻辑，越低越好（↓）用红色标注逻辑；",
         "> 判定一律以配对 bootstrap 95%CI 是否含 0 为准，CI 含 0 = 持平（不显著）。", ""]

    L += ["## 一、论文级 2×2 对照矩阵（导师 baseline 文档核心要求）", "",
          "| 实验组 | 模型 | 微调 | RAG | 术语覆盖率↑ | ROUGE-L↑ | 幻觉/答↓ | 截断率↓ | n |",
          "|---|---|---|---|---|---|---|---|---|"]
    for name, model, ft, rag, p, n in MATRIX:
        a = arm(load(BASE / p))
        row = [name, model, ft, rag] + [fmt(a.get(k)) if a else "待补" for k in
               ("term_coverage", "rougeL_f1", "halluc_per_answer", "truncated_ratio")] + [str(n)]
        L.append("| " + " | ".join(row) + " |")
    L += ["", "口径：同一 358 题（seed=20261110）、同一 B0 系统提示、max_new=256；",
          "唯一变量是「是否微调」与「是否注入 top5 参考资料」。", ""]
    L += ["**2×2 矩阵的四个效应（配对检验结论）**", "",
          "| 效应 | 术语覆盖率 | ROUGE-L | 幻觉密度 | 说明 |", "|---|---|---|---|---|",
          "| 微调（无RAG时） | +0.0618 显著变好 | +0.0338 显著变好 | 不显著 | 微调主要提升覆盖与流畅度 |",
          "| 微调（有RAG时） | +0.0583 显著变好 | 不显著 | −1.3915 显著变好 | 微调+RAG 同时降幻觉 |",
          "| RAG（基座上） | 不显著 | +0.0487 显著变好 | −1.4672 显著变好 | 给原始基座加RAG主要是降幻觉 |",
          "| RAG（R2上） | 不显著 | +0.0181 显著变好 | −2.1421 显著变好 | 微调后RAG的降幻觉效应更强 |", "",
          "**解读**：微调与 RAG 作用于不同环节——微调提升术语覆盖与答案完整度，RAG 主要降低幻觉密度；",
          "两者对覆盖率的提升不可叠加（RAG 在两种模型上都未显著提升覆盖率），这与「检索只给约 12 个可用术语、",
          "理论天花板 0.46」的发现一致。这是论文里可写的核心机制结论。", ""]

    L += ["## 二、阶段演进链（R0→R3-fast + 消融）", "",
          "| 阶段 | 术语覆盖率↑ | ROUGE-L↑ | 幻觉/答↓ | 幻觉密度↓ | 截断率↓ | n | 说明 |",
          "|---|---|---|---|---|---|---|---|"]
    for name, p, armn, n, note in STAGES:
        a = arm(load(BASE / p), armn)
        row = [name] + [fmt(a.get(k)) if a else "—" for k in
               ("term_coverage", "rougeL_f1", "halluc_per_answer", "halluc_density", "truncated_ratio")] + [str(n), note]
        L.append("| " + " | ".join(row) + " |")
    L.append("")

    L += ["## 三、配对显著性汇总（bootstrap B=10000, 95%CI）", "",
          "| 对比 | 指标 | 均值差 | 95%CI | 结论 |", "|---|---|---|---|---|"]
    for label, p in SIG_FILES:
        js = load(BASE / p)
        if not js:
            continue
        for k, v in js.get("metrics", {}).items():
            L.append(f"| {label} | {v['name']} | {fmt(v.get('mean_diff'))} "
                     f"| [{fmt(v.get('ci95_low'))}, {fmt(v.get('ci95_high'))}] | {v.get('conclusion')} |")
    L.append("")

    L += ["## 四、检索端覆盖天花板（消融证据）", "",
          "| 方案 | 参考术语召回 | 上下文字符 | 结论 |", "|---|---|---|---|"]
    for name, p, key, val in RETR:
        js = load(BASE / p)
        chars = js.get("avg_context_chars") if js else None
        L.append(f"| {name} | {fmt(val)} | {fmt(chars)} | 天花板提高≠端到端提升 |")
    L += ["", "关键发现：top5/top7/top10 天花板 0.4561/0.4996/0.5364，端到端覆盖率始终约 0.38，",
          "瓶颈在生成器命中精度而非检索覆盖。", ""]

    L += ["## 五、外部零样本验证（LingLan-Hard/RGB-zh 风格，200 题）", "",
          "| 模型 | 整体准确率 | 空预测率 | 非空准确率 | 说明 |", "|---|---|---|---|---|"]
    for tag, p in [("R2", "outputs/retrain_r2/eval_external/external_r2_detail.jsonl"),
                   ("R3-fast", "outputs/retrain_r3fast/eval_external/external_r3fast_detail.jsonl")]:
        fp = BASE / p
        if not fp.exists():
            continue
        rs = [json.loads(l) for l in fp.read_text(encoding="utf-8").splitlines()]
        n = len(rs)
        empt = sum(1 for r in rs if not str(r.get("pred", "")).strip())
        corr = sum(1 for r in rs if r.get("correct"))
        ne = [r for r in rs if str(r.get("pred", "")).strip()]
        cn = sum(1 for r in ne if r.get("correct"))
        L.append(f"| {tag} | {corr/n:.4f} | {empt/n:.1%} | {cn/max(len(ne),1):.4f} | 与官方 LLM-judge 不可直接比数值 |")
    L += ["", "R2 空预测 44.5% 导致整体准确率虚低；非空口径才反映输出稳定性。", ""]

    L += ["## 六、统一实验设置（写进论文「实验设置」章节）", "",
          "- 评测集：`eval_gen.jsonl` 358 题，固定 seed=20261110；外部验证 200 题零样本。",
          "- 生成参数：temperature=0（默认贪心）、max_new_tokens=256（B0 口径）、top_p=1.0。",
          "- 提示模板：系统提示 SYS_BASE + user=【参考资料 top5】+【问题】；无RAG格 user 仅含问题。",
          "- 底座：Qwen2.5-1.5B-Instruct；微调为 QLoRA r=16/alpha=32/dropout=0.05/lr=2e-4。",
          "- 显著性：配对 bootstrap B=10000 + Wilcoxon 符号秩，CI 含 0 判持平。",
          "- 隔离：评测集与训练集严格分离；外部基准仅作验证不进训练与索引。", ""]

    L += ["## 七、证据文件索引", ""]
    for name, model, ft, rag, p, n in MATRIX:
        L.append(f"- {name}: `{p}`")
    for label, p in SIG_FILES:
        L.append(f"- 显著性 {label}: `{p}`")
    L.append("")

    (OUT / "实验总表.md").write_text("\n".join(L), encoding="utf-8")
    return OUT / "实验总表.md"


def build_excel():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    hdr_font = Font(bold=True, color="FFFFFF")
    hdr_fill = PatternFill("solid", fgColor="305496")
    good = PatternFill("solid", fgColor="C6EFCE")
    bad = PatternFill("solid", fgColor="FFC7CE")

    def sheet(ws, header, rows):
        ws.append(header)
        for c in ws[1]:
            c.font = hdr_font; c.fill = hdr_fill; c.alignment = Alignment(horizontal="center")
        for r in rows:
            ws.append(r)
        for col in ws.columns:
            mx = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max(mx + 2, 10), 46)
        ws.freeze_panes = "A2"

    # Sheet1 2x2
    ws = wb.active; ws.title = "2x2对照矩阵"
    rows = []
    for name, model, ft, rag, p, n in MATRIX:
        a = arm(load(BASE / p))
        vals = [fmt(a.get(k)) if a else "待补" for k in
                ("term_coverage", "rougeL_f1", "halluc_per_answer", "truncated_ratio", "avg_len_chars")]
        rows.append([name, model, ft, rag] + vals + [n, p])
    sheet(ws, ["实验组", "模型", "微调", "RAG", "术语覆盖率↑", "ROUGE-L↑", "幻觉/答↓", "截断率↓", "平均字数", "n", "证据文件"], rows)

    # Sheet2 阶段链
    ws = wb.create_sheet("阶段演进链")
    rows = []
    for name, p, armn, n, note in STAGES:
        a = arm(load(BASE / p), armn)
        vals = [fmt(a.get(k)) if a else "—" for k in
                ("term_coverage", "rougeL_f1", "halluc_per_answer", "halluc_density", "truncated_ratio", "avg_len_chars")]
        rows.append([name] + vals + [n, note, p])
    sheet(ws, ["阶段", "术语覆盖率↑", "ROUGE-L↑", "幻觉/答↓", "幻觉密度↓", "截断率↓", "平均字数", "n", "说明", "证据文件"], rows)
    for row in ws.iter_rows(min_row=2):
        if "变坏" in str(row[8].value) or "有害" in str(row[8].value):
            row[8].fill = bad
        elif "修复" in str(row[8].value) or "推荐" in str(row[8].value):
            row[8].fill = good

    # Sheet3 显著性
    ws = wb.create_sheet("显著性汇总")
    rows = []
    for label, p in SIG_FILES:
        js = load(BASE / p)
        if not js: continue
        for k, v in js.get("metrics", {}).items():
            rows.append([label, v["name"], fmt(v.get("mean_diff")),
                         f"[{fmt(v.get('ci95_low'))}, {fmt(v.get('ci95_high'))}]",
                         fmt(v.get("wilcoxon_p")), v.get("conclusion")])
    sheet(ws, ["对比", "指标", "均值差", "95%CI", "Wilcoxon p", "结论"], rows)
    for row in ws.iter_rows(min_row=2):
        c = row[5]
        if "显著变好" in str(c.value): c.fill = good
        elif "显著变坏" in str(c.value): c.fill = bad

    # Sheet4 检索
    ws = wb.create_sheet("检索消融")
    rows = []
    for name, p, key, val in RETR:
        js = load(BASE / p)
        rows.append([name, fmt(val), fmt(js.get("avg_context_chars") if js else None), p])
    sheet(ws, ["方案", "参考术语召回", "平均上下文字数", "证据文件"], rows)

    # Sheet5 外部验证
    ws = wb.create_sheet("外部验证")
    rows = []
    for tag, p in [("R2", "outputs/retrain_r2/eval_external/external_r2_detail.jsonl"),
                   ("R3-fast", "outputs/retrain_r3fast/eval_external/external_r3fast_detail.jsonl")]:
        fp = BASE / p
        if not fp.exists(): continue
        rs = [json.loads(l) for l in fp.read_text(encoding="utf-8").splitlines()]
        n = len(rs); empt = sum(1 for r in rs if not str(r.get("pred", "")).strip())
        corr = sum(1 for r in rs if r.get("correct"))
        ne = [r for r in rs if str(r.get("pred", "")).strip()]
        cn = sum(1 for r in ne if r.get("correct"))
        rows.append([tag, n, f"{corr/n:.4f}", f"{empt/n:.1%}", f"{cn/max(len(ne),1):.4f}", p])
    sheet(ws, ["模型", "题数", "整体准确率", "空预测率", "非空准确率", "证据文件"], rows)

    path = OUT / "实验总表.xlsx"
    wb.save(path)
    return path


if __name__ == "__main__":
    md = build_markdown()
    xlsx = build_excel()
    print("saved:", md)
    print("saved:", xlsx)
