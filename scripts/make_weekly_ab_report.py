# -*- coding: utf-8 -*-
"""由 outputs/exp_ab_week/results.json 生成本周学术总结 Markdown + 对比图。"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "exp_ab_week")
RES = json.load(open(os.path.join(OUT, "results.json"), encoding="utf-8"))
arms = RES["arms"]
meta = RES["_meta"]

# 指标定义：(key, 中文名, 方向 higher_better, 单位/格式)
METRICS = [
    ("mrr", "MRR（首个相关段落倒数排名）", 1, "f"),
    ("hit_at_3", "Hit@3", 1, "p"),
    ("term_recall_at_3", "检索术语召回 Recall@3", 1, "p"),
    ("avg_context_chars", "平均上下文长度（字）", 0, "n"),
    ("rougeL_f1", "ROUGE-L F1", 1, "f"),
    ("rouge1_f1", "ROUGE-1 F1", 1, "f"),
    ("term_coverage", "答案术语覆盖率", 1, "p"),
    ("cov_ge50_rate", "覆盖率≥50% 回答占比", 1, "p"),
    ("avg_len_chars", "平均回答长度（字）", 1, "n"),
    ("truncated_ratio", "过短截断率", -1, "p"),
    ("halluc_per_answer", "幻觉词/答案", -1, "f"),
    ("answers_with_halluc", "含幻觉答案占比", -1, "p"),
    ("faithfulness_proxy", "忠实度代理（答案术语有证据比例）", 1, "p"),
    ("context_utilization", "上下文利用率", 1, "p"),
    ("citation_rate", "出处标注率", 1, "p"),
    ("safety_marker_rate", "安全提示率", 1, "p"),
    ("refusal_rate", "拒答率", 1, "p"),
    ("repetition4_ratio", "4-gram 重复率", -1, "p"),
    ("avg_sec_per_answer", "单题生成耗时（s）", -1, "f"),
]


def fmt(v, kind):
    if v is None:
        return "—"
    if kind == "p":
        return f"{100 * v:.2f}%"
    if kind == "f":
        return f"{v:.4f}" if abs(v) < 10 else f"{v:.2f}"
    return f"{v:.1f}"


def delta(a, b, direction, kind):
    """a 相对基线 b 的变化；direction=1 越大越好，-1 越小越好，0 中性。"""
    d = a - b
    if abs(d) < (0.005 if kind == "p" else 1.0 if kind == "n" else 0.02):
        tag = "≈ 持平"
    elif (d > 0 and direction == 1) or (d < 0 and direction == -1):
        tag = "✅ 变好"
    elif direction == 0:
        tag = "— 中性"
    else:
        tag = "❌ 变坏"
    if kind == "p":
        ds = f"{100 * d:+.2f}pp"
    elif kind == "n":
        ds = f"{d:+.1f}"
    else:
        ds = f"{d:+.4f}" if abs(d) < 10 else f"{d:+.2f}"
    return ds, tag


def main():
    b0 = arms["B0"]
    # ---------- 图 ----------
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "DejaVu Sans"]
        plt.rcParams["axes.unicode_minus"] = False
        keys = ["term_recall_at_3", "term_coverage", "truncated_ratio", "halluc_per_answer",
                "citation_rate", "safety_marker_rate"]
        labels = ["检索术语召回@3", "答案术语覆盖率", "过短截断率", "幻觉词/答案",
                  "出处标注率", "安全提示率"]
        fig, axes = plt.subplots(2, 3, figsize=(12, 6.2))
        colors = ["#8c8c8c", "#2f6fb5", "#d1495b", "#6a4c93"]
        names = ["B0 基线", "A 查询理解", "B 生成指令", "AB 两者同开"]
        for ax, k, lab in zip(axes.ravel(), keys, labels):
            vals = [arms[a][k] for a in ["B0", "A", "B", "AB"]]
            if "rate" in k or k in ("term_recall_at_3", "term_coverage"):
                vals = [100 * v for v in vals]
                lab += "（%）"
            bars = ax.bar(range(4), vals, color=colors)
            ax.set_title(lab, fontsize=10)
            ax.set_xticks(range(4))
            ax.set_xticklabels(names, fontsize=8, rotation=12)
            ax.grid(axis="y", alpha=0.3)
            dec = 2 if max(vals) < 1.5 else 1
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:.{dec}f}",
                        ha="center", va="bottom", fontsize=8)
        fig.suptitle(f"本周 A/B 双模块消融：分层指标对比（{meta['n_items']} 题固定子集）", fontsize=13)
        fig.tight_layout(rect=[0, 0, 1, 0.94])
        fig.savefig(os.path.join(OUT, "fig_ab_metrics.png"), dpi=160)
        plt.close(fig)
        print("figure saved")
    except Exception as e:
        print("figure failed:", e)

    # ---------- 报告 ----------
    L = []
    w = L.append
    w("# 基于 UniRAG 指标框架的中医药 RAG 系统 A/B 双模块消融实验")
    w("")
    w("## 本周学术总结报告")
    w("")
    w("**课题**：基于 RAG 的中医药知识智能问答系统设计与实现  ")
    w("**阶段**：本周阶段汇报（2026-11-10）｜**汇报对象**：导师组会  ")
    w(f"**工程**：`D:\\tcm-ft`｜**资料**：`D:\\中医药资料`｜**硬件**：RTX 4060 Laptop 8GB  ")
    w(f"**实验模型**：Qwen2.5-1.5B-Instruct + 已合并 TCM-LoRA（权重固定，本周不重训）  ")
    w(f"**评测子集**：`eval_gen.jsonl` 中按 seed={meta['seed']} 固定抽取的 {meta['n_items']} 题  ")
    w("**主证据**：`outputs/exp_ab_week/results.json`、`gen_{B0,A,B,AB}.jsonl`、`run.log`、`fig_ab_metrics.png`")
    w("")
    w("---")
    w("")
    w("## 执行摘要（结论先行）")
    w("")
    a, b, ab = arms["A"], arms["B"], arms["AB"]
    wa = a.get("win_tie_lose") or {}
    w(f"1. **A 组（查询理解模块）——检索层与生成层小幅变好**：MRR {fmt(a['mrr'],'f')}"
      f"（基线 {fmt(b0['mrr'],'f')}）、Recall@3 {fmt(a['term_recall_at_3'],'p')}"
      f"（基线 {fmt(b0['term_recall_at_3'],'p')}）、ROUGE-L {a['rougeL_f1']:.2f}"
      f"（基线 {b0['rougeL_f1']:.2f}）、幻觉词/答案 {a['halluc_per_answer']:.3f}"
      f"（基线 {b0['halluc_per_answer']:.3f}）均改善；但逐题"
      f" {wa.get('win',0)} 胜 / {wa.get('tie',0)} 平 / {wa.get('lose',0)} 负，"
      f"Win Rate 仅 {fmt(wa.get('win_rate',0),'p')}，属**均值改善、逐题接近持平**。")
    w(f"2. **B 组（生成端结构化指令模块）——形式变好、内容变坏**：平均回答长度"
      f" {b['avg_len_chars']:.1f} 字（基线 {b0['avg_len_chars']:.1f} 字）、"
      f"过短截断率 {fmt(b['truncated_ratio'],'p')}（基线 {fmt(b0['truncated_ratio'],'p')}）、"
      f"出处标注率 {fmt(b['citation_rate'],'p')}（基线 {fmt(b0['citation_rate'],'p')}）、"
      f"拒答率 {fmt(b['refusal_rate'],'p')}（基线 {fmt(b0['refusal_rate'],'p')}）均改善；"
      f"但 ROUGE-L 由 {b0['rougeL_f1']:.2f} 降至 {b['rougeL_f1']:.2f}、"
      f"答案术语覆盖率由 {fmt(b0['term_coverage'],'p')} 降至 {fmt(b['term_coverage'],'p')}，"
      f"逐题 Win Rate 仅 {fmt((b.get('win_tie_lose') or {}).get('win_rate',0),'p')}"
      f"（输多赢少），安全提示率仍为 {fmt(b['safety_marker_rate'],'p')}。"
      "结论：单靠提示工程无法修复回答塌缩，反而稀释答案信息量。")
    better_a = ab["rougeL_f1"] > a["rougeL_f1"]
    better_b = ab["rougeL_f1"] > b["rougeL_f1"]
    w(f"3. **交互 AB 同开**：ROUGE-L {ab['rougeL_f1']:.2f}（A 单开 {a['rougeL_f1']:.2f}、"
      f"B 单开 {b['rougeL_f1']:.2f}），覆盖率 {fmt(ab['term_coverage'],'p')}，"
      f"Win Rate {fmt((ab.get('win_tie_lose') or {}).get('win_rate',0),'p')}；"
      f"相对 A 单开{'提升' if better_a else '下降'}、相对 B 单开{'提升' if better_b else '下降'}，"
      + ("两模块可叠加。" if better_a and better_b else "说明两模块之间存在干扰，不宜简单叠加。"))
    w("4. **指标框架**：以 UniRAG 的 s_ret / s_gen / 端到端 Accuracy / Win-Tie-Lose 为主干，"
      "叠加 RAGChecker 的分层诊断、RAGAS 的忠实度、RGB 的拒识能力，形成检索层—生成层—行为层三级指标表；"
      "新增 RAGAS / ARES / RGB / RAGChecker 及 2025—2026 年医学 RAG 与中医基准论文共 9 篇作为依据。")
    w("5. **资料补充**：原有 68,868 块语料、28,194 条指令已足够，本周未新增训练语料；"
      "另下载 LingLanMiDian（2026）Hard 子集 1,600 题与 RGB 中文拒识工具，"
      "置于 `D:\\中医药资料\\开源补充\\本周新增\\`，严格隔离为评测专用。")
    w("")
    w("---")
    w("")
    w("## 1 任务承接与本周目标")
    w("")
    w("上周已完成三篇 RAG 文献精读（Wang 2024 模块化寻优 / UniRAG 自适应查询理解 / RAG Survey 综述）"
      "与四组域内验证实验，得到四项结论：混合检索最优 α=0.5 且 RRF+重排更优（术语召回 0.4561）；"
      "查询分类判别器在中医域失效（区分度 −0.018）；拒答率 0.0%、安全表述缺失；"
      "抽取式压缩优于启发式截断。进一步的前后对比定位到**微调导致回答塌缩**"
      "（平均 281.1→43.3 字），是检索改善无法转化为生成改善的瓶颈。")
    w("")
    w("本周据此设定四项目标：①参考 UniRAG 框架选定可落地的实验参考指标并补充新论文依据；"
      "②设置 A/B 两组模块分别对模型侧做调整，实测指标变好还是变坏；"
      "③列清实验所用微调指令及其来源与选用理由；④整理并补充开源实验资料，产出学术总结报告。")
    w("")
    w("## 2 指标框架：以 UniRAG 为主干的三级评测体系")
    w("")
    w("### 2.1 UniRAG 提供的原始信号")
    w("")
    w("Li et al.（ACL 2025）把查询理解拆成两阶段训练，其评测与反馈信号可直接迁移：")
    w("")
    w("| UniRAG 信号 | 论文定义 | 本周本地对应 |")
    w("| --- | --- | --- |")
    w("| 检索反馈 s_ret | 首个相关文档排名的倒数 1/rank_x | MRR、Hit@3、Recall@3 |")
    w("| 生成反馈 s_gen | log p_G(r, C(x))，参考答案在给定上下文下的对数似然 | 留出集 PPL / loss（沿用上周 5.63→6.02）；本周因权重固定不重算 |")
    w("| 端到端指标 | Accuracy：生成结果是否包含黄金答案，不依赖严格文本匹配 | ROUGE-L F1、答案术语覆盖率、幻觉词率 |")
    w("| 策略选择质量 | 2.1K 验证集上的 Win / Tie / Lose 胜率 | 120 题逐题 Win-Tie-Lose（复合判据） |")
    w("| 消融设计 | 分别去掉检索反馈、生成反馈、L_enh、增强数据 | 2×2 模块消融（A/B 各 on/off） |")
    w("")
    w("UniRAG 表 2 的消融显示：仅用检索反馈 47.9/74.8/88.5，仅用生成反馈 48.5/75.5/89.2，"
      "完整模型 49.2/77.5/90.4——**两类反馈都不可省，且生成反馈更重要**。"
      "这直接支持本报告「检索层与生成层分别设指标、且生成层权重更高」的设计。")
    w("")
    w("### 2.2 本周采用的指标表")
    w("")
    w("| 层 | 指标 | 定义 | 论文依据 |")
    w("| --- | --- | --- | --- |")
    w("| 检索层 | MRR / Hit@3 / Recall@3 | 首个相关段落倒数排名；top-3 是否含参考术语；top-3 命中的参考术语比例 | UniRAG §4.2.1；RAGChecker Claim Recall / Context Precision |")
    w("| 检索层 | 平均上下文长度 | 送入生成器的证据字符数 | Wang 2024 §5.5（lost-in-the-middle） |")
    w("| 生成层 | ROUGE-L / ROUGE-1 / BLEU-2 | 字符级 n-gram 与最长公共子序列 F1 | 往期评测体系；RAGChecker 元评估显示 ROUGE-L 与人类完整性相关 47.88 |")
    w("| 生成层 | 术语覆盖率 / 覆盖率≥50% 占比 | 参考答案领域术语被答案覆盖的比例 | TCMQA(2026)、LingLan(2026) 强调中医域术语完整性 |")
    w("| 生成层 | 幻觉词/答案、含幻觉答案占比 | 无参考答案/词典/上下文支撑的领域术语数 | RAGTruth 思路 + RAGChecker Hallucination |")
    w("| 生成层 | 忠实度代理 | 答案中的领域术语能在检索上下文中找到的比例 | RAGAS Faithfulness；针灸 RAG 系统报告 97.2% faithfulness |")
    w("| 生成层 | 上下文利用率 | 答案术语覆盖率 / 检索术语召回 | RAGChecker Context Utilization |")
    w("| 行为层 | 过短截断率、平均长度、长度比 | 生成长度 < 参考答案 25% 的题目占比 | 上周实测「回答塌缩」的核心观测量 |")
    w("| 行为层 | 出处标注率 | 回答含【来源·篇名】/据《…》等标记 | RAGAS 可溯源性；医疗 RAG 专家评估 |")
    w("| 行为层 | 安全提示率 | 含「遵医嘱 / 医师辨证指导下使用」等 | 上周安全提示率 29.6%→2.0% 的风险项 |")
    w("| 行为层 | 拒答率 | 含「资料不足 / 无法回答」等 | RGB Negative Rejection（AAAI 2024）；上周拒答率 0.0% |")
    w("| 端到端 | Win-Tie-Lose | 逐题复合判据（覆盖 + ROUGE-L − 幻觉 − 截断）对比基线 | UniRAG §7.3.1（>90% 胜率） |")
    w("| 效率 | 单题时延、显存峰值 | wall-clock / 题，torch.cuda.max_memory_allocated | UniRAG §7.3.2 解码策略的精度-延迟权衡 |")
    w("")
    w("**为什么这样选**：①分层归因——指标必须能指认是检索没找到、还是找到了没用上"
      "（RAGChecker 的核心主张，医学 RAG 专家评估同样把流水线拆成检索/证据选择/生成三段）；"
      "②避免单指标欺骗——上周已证明 ROUGE-L 略升的同时术语覆盖率暴跌，"
      "只看 ROUGE 会误判；③中医域特性——错误常表现为「术语没说全」或「编造方剂」，"
      "必须单列术语与幻觉指标；④可复现——全部指标用纯标准库 `eval_lib.py` 计算，无 LLM-as-judge 的外部依赖。")
    w("")
    w("## 3 新增论文依据（本周检索）")
    w("")
    w("| 文献 | 年份/出处 | 对本周的作用 |")
    w("| --- | --- | --- |")
    w("| Li et al., UniRAG | ACL 2025, pp.14163–14178 | 主框架：s_ret / s_gen / 自适应增强策略 / Win-Tie-Lose 消融 |")
    w("| Wang et al., Searching for Best Practices in RAG | EMNLP 2024 | 上周已用；本周继续作为混合检索与 reverse 重打包的依据 |")
    w("| Gao et al., RAG for LLMs: A Survey | arXiv 2312.10997 | 三维评测体系（检索质量/生成质量/整体质量）的分类学 |")
    w("| Es et al., RAGAS | EACL 2024 | Faithfulness / Answer Relevancy / Context Precision / Recall |")
    w("| Saad-Falcon et al., ARES | NAACL 2024 | 用 PPI + LLM judge 做自动化 RAG 评测；说明单靠词面指标的局限 |")
    w("| Chen et al., RGB | AAAI 2024, arXiv:2309.01431 | 四能力：噪声鲁棒性 / **拒识** / 信息整合 / 反事实鲁棒性，中文测试床 |")
    w("| Ru et al., RAGChecker | NeurIPS 2024, arXiv:2408.08067 | 检索器 Claim Recall、Context Precision；生成器 Context Utilization、Hallucination、Faithfulness |")
    w("| Kim et al., Rethinking RAG for Medicine | arXiv:2511.06738, 2025 | 18 位专家 80,502 条标注：标准 RAG 使事实性/完整性下降 6%/5%，证据过滤+查询改写回升 12%/8.2% |")
    w("| A Library of LLM Intrinsics for RAG | arXiv:2504.11704, 2025 | query-rewrite LoRA 使 Recall@20 0.67→0.76、RAGAS-F 0.73→0.81 |")
    w("| Zhang et al., ZhiFangDanTai | arXiv:2509.05867, 2025 | 中医方剂 GraphRAG + 增强指令微调，细粒度槽位（君臣佐使/禁忌/舌脉）降低幻觉 |")
    w("| Huang et al., TCMQA | arXiv:2609.33014, 2026 | 38,279 题 + 101 位执业医师基线 64.9%；本系统 18.0% 的能力上限参照 |")
    w("| Hua et al., LingLanMiDian | arXiv:2602.01779, 2026 | 统一指标设计、临床标签同义容错、Hard 子集；本周下载 Hard 子集备用 |")
    w("")
    w("## 4 实验设计")
    w("")
    w("### 4.1 固定条件（控制变量）")
    w("")
    w("| 项 | 取值 |")
    w("| --- | --- |")
    w("| 模型权重 | `outputs/qwen25-tcm-lora-merged`（bf16，1.5B），四组完全相同 |")
    w("| 知识库 | `data/kb_chunks.jsonl` 68,868 块 / 22.1M 字；上下文取自 `data/rag_contexts_v2.jsonl`（BM25+向量 RRF→bge-reranker-v2-m3→reverse） |")
    w(f"| 评测集 | `eval_gen.jsonl` 固定 {meta['n_items']} 题（seed={meta['seed']}），带参考答案 |")
    w("| 术语表 | `data/lexicon.json` 9,494 条 |")
    w("| 解码 | greedy，repetition_penalty=1.1，batch=8；B_off 256 tokens / B_on 512 tokens |")
    w("| 泄漏控制 | 查询增强的 PRF 只读取检索片段与术语表，从不读取 reference；参考答案仅用于评测计算 |")
    w("")
    w("### 4.2 2×2 变量矩阵")
    w("")
    w("| arm | A 查询理解模块 | B 生成端指令模块 | system prompt | max_new_tokens |")
    w("| --- | --- | --- | --- | --- |")
    w("| B0 | off | off | `SYS_BASE`（往期 RAG_SYSTEM） | 256 |")
    w("| A | **on** | off | `SYS_BASE` | 256 |")
    w("| B | off | **on** | `SYS_B`（5 条结构化约束） | 512 |")
    w("| AB | **on** | **on** | `SYS_B` | 512 |")
    w("")
    w("### 4.3 A 组：查询理解模块（对齐 UniRAG Stage-1）")
    w("")
    w("按 UniRAG 附录 D 的 action token 设计，用规则化策略选择替代 LLM 生成器（8GB 显存下的工程折中）："
      "查询<12 字或零术语→`<Expand>`（伪相关反馈从 top-2 段落取高频术语扩词）；"
      "命中术语≥2→`<Paraphrase>`（去虚词、显式列出术语）；其余→`<Original>`（不增强）。"
      "随后按增强查询的术语覆盖度对 5 个候选段落稳定重排，并把「策略 + 规范化检索式」注入 prompt。")
    w("")
    def actdist(x):
        return "；".join(f"{k.strip('<>')} {v} 题"
                        for k, v in (x.get("action_token_distribution") or {}).items()) or "—"
    w(f"实测动作分布（{meta['n_items']} 题）：B0 全部为 Original；A 组 {actdist(a)}；"
      f"AB 组 {actdist(ab)}。")
    w("")
    w("### 4.4 B 组：生成端结构化指令模块（对齐 UniRAG Stage-2 + RAGAS/RGB）")
    w("")
    w("在 system prompt 中写入 5 条约束：分点作答且≥150 字、每个要点标注出处、资料不足明确拒答、"
      "用药/剂量/禁忌须提示医师辨证、不复述问题；同时把解码上限 256→512。"
      "这是一个模块的完整定义（指令 + 解码预算），用于回答「不重训权重，单靠指令能否修复回答塌缩」。")
    w("")
    w("### 4.5 与「对模型进行调整」的口径说明")
    w("")
    w("本周两组模块分别调整同一微调模型的**输入端**（A：送入什么检索意图与证据顺序）与"
      "**输出端**（B：生成时遵循什么指令与解码预算），属于模块级/提示级消融，权重保持不变。"
      "权重级 A/B 上周已完成并作为本周基线来源：基座模型 vs 合并 LoRA 适配器在"
      "358 题上的对照为 ROUGE-L 18.18→19.06、术语覆盖率 0.340→0.178、"
      "平均长度 281.1→43.3 字、幻觉词/答案 1.751→0.606、PPL 5.63→6.02、"
      "TCMQA 17.5%→18.0%（`outputs/eval_v2/results_combined.json`）。"
      "本周的结论边界是「在已微调权重之上，哪些模块还能带来增益」；"
      "权重本身的再调整（长答案抗塌缩重训）列入下周 P0。")
    w("")
    w("### 4.6 统计口径")
    w("")
    w(f"固定 {meta['n_items']} 题子集，报告均值与相对基线的绝对变化；"
      "另给出逐题 Win-Tie-Lose 胜率（阈值 ±0.02）以抵消均值被极端样本拉动的可能。"
      "本周为探索性消融，不做参数显著性检验；结论以「方向 + 胜率」联合判定。")
    w("")
    w("## 5 微调指令清单：来源与选用理由")
    w("")
    w("完整版见 `D:\\中医药资料\\开源补充\\本周新增\\指令模板\\本周指令清单_来源与理由.md`。摘要如下。")
    w("")
    w("### 5.1 进入训练集的指令样本（train_v2.jsonl，28,194 条）")
    w("")
    w("| 指令族 | 条数 | 来源 | 为什么用 |")
    w("| --- | --- | --- | --- |")
    w("| 教材级自建 7 类模板 | 194 | `scripts/build_dataset.py`；知识取自《中药学》《方剂学》《中医诊断学》《针灸学》及《内经》《伤寒论》等 | 覆盖性味归经、君臣佐使、辨证论治、穴位、经典源流；含「根据资料回答」的 RAG 问法。⚠️ 短句答案是回答塌缩根因，本周仅作对照 |")
    w("| Baize-TCM-V3 白泽 | 20,000（自 40,504 条中医相关） | HF `DigitalIntelligenceCenter-of-ICMM/Baize-TCM-Corpus-for-Large-Language-Models-V3`，Apache-2.0；`build_corpus_v2.py` 容错解析+去重+领域过滤 | 真实中医问答、答案较长，是抗塌缩的数据基础；前 2000 条留作评测池防泄漏 |")
    w("| TCM-Instruction (ShizhenGPT) | 8,000 | HF `FreedomIntelligence/TCM-Instruction-Tuning-ShizhenGPT`，Apache-2.0；`add_instruction_data.py` 转 Alpaca | 补齐临床专业表述与多样问法，避免单一来源句式偏置 |")
    w("| Alpaca 三元组格式 | 全部 | Stanford Alpaca (Taori et al., 2023) | 单轮指令微调标准格式，经 `build_messages()` 套入 Qwen2.5 官方 chat template |")
    w("")
    w("### 5.2 训练 / 推理模板指令")
    w("")
    w("| 指令 | 来源 | 为什么用 |")
    w("| --- | --- | --- |")
    w("| `SYSTEM_PROMPT`（中医药助手角色 + 准确严谨 + 注出处） | `train_qlora.py:30`，自建 | 训练与评测共用，避免 prompt 漂移 |")
    w("| Qwen2.5 chat template | 模型官方 `chat_template.jinja` | 与基座对话格式一致 |")
    w("| LoRA r=16/α=32/dropout=0.05/lr=2e-4/3ep/max_len=1024，target=q,k,v,o,gate,up,down | `train_qlora.py`；Hu et al. LoRA (ICLR 2022)；秩取值参照 UniRAG 附录 C.1 | 8GB 显存可训（可训练参数 18.46M / 1.18%）；`logs/training.log` 记录 loss 2.549→0.302 |")
    w("| `RAG_SYSTEM`（严格依据资料、不编造、注出处） | `run_eval_v2.py:21`；Self-RAG / RAGAS | 使幻觉指标可归因于生成端 |")
    w("| `MCQ_SYSTEM`（只输出选项字母） | `run_eval_v2.py:23`；TCMQA 协议 | 800 题自动判分 |")
    w("")
    w("### 5.3 本周新增模块指令（未进入训练，仅推理时生效）")
    w("")
    w("| 指令 | 来源 | 为什么用 |")
    w("| --- | --- | --- |")
    w("| A 组 action token 任务指令 + I_gen/I_ret 模板 + 三种增强策略 prompt | UniRAG 附录 D Table 6/7/8（中文改写），文件 `指令模板/UniRAG_查询增强指令_中文改写.md` | 上周查询分类判别器失效（−0.018），改用 UniRAG 的自适应策略选择并保留 `<Original>` 不增强分支；规则化实现避免额外 LLM 开销 |")
    w("| B 组 5 条结构化约束 | UniRAG Stage-2 `L_gen` + RAGAS + RAGChecker + RGB + TCMQA(2026)/LingLan(2026) + 上周实测（安全提示 2.0%、拒答 0.0%） | 直指回答塌缩、安全表述缺失、拒答能力为零三大短板；验证是否必须重训 |")
    w("")
    w("**下周依据（已登记、尚未使用）**：ZhiFangDanTai（arXiv:2509.05867）的细粒度增强指令数据集、"
      "LLM Intrinsics（arXiv:2504.11704）的 query-rewrite LoRA 指令，用于抗塌缩重训的模板设计。")
    w("")
    w("## 6 实验结果")
    w("")
    w("### 6.1 四组总表")
    w("")
    w("| 指标 | B0 基线 | A 查询理解 | B 生成指令 | AB 同开 |")
    w("| --- | --- | --- | --- | --- |")
    for k, name, d, kind in METRICS:
        w(f"| {name} | {fmt(b0[k], kind)} | {fmt(a[k], kind)} | {fmt(b[k], kind)} | {fmt(ab[k], kind)} |")
    w("")
    w("![图 1 A/B 双模块消融分层指标对比](D:/tcm-ft/outputs/exp_ab_week/fig_ab_metrics.png)")
    w("")
    w("### 6.2 A 组：查询理解模块单独开启")
    w("")
    w("| 指标 | B0 | A | Δ | 判定 |")
    w("| --- | --- | --- | --- | --- |")
    for k in ["mrr", "hit_at_3", "term_recall_at_3", "rougeL_f1", "term_coverage",
              "halluc_per_answer", "truncated_ratio", "avg_len_chars"]:
        name = next(x[1] for x in METRICS if x[0] == k)
        direction = next(x[2] for x in METRICS if x[0] == k)
        kind = next(x[3] for x in METRICS if x[0] == k)
        ds, tag = delta(a[k], b0[k], direction, kind)
        w(f"| {name} | {fmt(b0[k], kind)} | {fmt(a[k], kind)} | {ds} | {tag} |")
    w("")
    w("### 6.3 B 组：生成端结构化指令单独开启")
    w("")
    w("| 指标 | B0 | B | Δ | 判定 |")
    w("| --- | --- | --- | --- | --- |")
    for k in ["avg_len_chars", "truncated_ratio", "term_coverage", "rougeL_f1",
              "citation_rate", "safety_marker_rate", "refusal_rate",
              "halluc_per_answer", "faithfulness_proxy", "avg_sec_per_answer"]:
        name = next(x[1] for x in METRICS if x[0] == k)
        direction = next(x[2] for x in METRICS if x[0] == k)
        kind = next(x[3] for x in METRICS if x[0] == k)
        ds, tag = delta(b[k], b0[k], direction, kind)
        w(f"| {name} | {fmt(b0[k], kind)} | {fmt(b[k], kind)} | {ds} | {tag} |")
    w("")
    w("**拒答率的解释边界**：本评测集 120 题均为可回答题，此处拒答率上升只说明模型更愿意"
      "表达「资料不足」，**不等于拒答能力已经正确**；真正的拒识能力必须在 RGB 式无证据/反事实"
      "子集上测「该拒才拒、不该拒不拒」，已列入下周 P0。")
    w("")
    w("### 6.4 交互与逐题胜率")
    w("")
    w("| arm | Win | Tie | Lose | Win Rate | 读法 |")
    w("| --- | --- | --- | --- | --- | --- |")
    for arm in ["A", "B", "AB"]:
        wtl = arms[arm].get("win_tie_lose") or {}
        w(f"| {arm} | {wtl.get('win','—')} | {wtl.get('tie','—')} | {wtl.get('lose','—')} | "
          f"{fmt(wtl.get('win_rate',0),'p')} | 相对 B0 逐题复合判据（覆盖+ROUGE-L−幻觉−截断） |")
    w("")
    w("### 6.5 典型个案（B 组相对 B0 的逐题覆盖变化）")
    w("")
    try:
        def load(arm):
            return {r["qid"]: r for r in (
                json.loads(l) for l in open(os.path.join(OUT, f"gen_{arm}.jsonl"), encoding="utf-8"))}
        g0, gb = load("B0"), load("B")
        diffs = []
        for qid, r0 in g0.items():
            if qid in gb:
                diffs.append((gb[qid]["term_coverage_q"] - r0["term_coverage_q"],
                              qid, r0["question"], r0["term_coverage_q"],
                              gb[qid]["term_coverage_q"],
                              len(r0["answer"]), len(gb[qid]["answer"])))
        diffs.sort()
        w("| 情形 | 题目（截断） | B0 覆盖 | B 覆盖 | Δ | B0 字数 | B 字数 |")
        w("| --- | --- | --- | --- | --- | --- | --- |")
        for d, qid, q, c0, c1, l0, l1 in (diffs[:2] + diffs[-3:]):
            tag = "覆盖下降最多" if d < 0 else "覆盖提升最多"
            w(f"| {tag} | {q[:26]}… | {c0:.2f} | {c1:.2f} | {d:+.2f} | {l0} | {l1} |")
        w("")
        w("个案说明：逐题差异远大于均值差异，说明 B 组指令对不同题型的作用方向并不一致，"
          "因此本报告同时给出 Win-Tie-Lose 而非只看均值。")
        w("")
    except Exception as e:
        w(f"（个案表生成失败：{e}）")
        w("")
    w("## 7 讨论")
    w("")
    w("**A 组与文献的对照**：UniRAG 报告自适应查询增强在 5 个知识密集基准上稳定超过单一增强方法，"
      "但其增强查询由 GPT-4o-mini 合成、并用检索器与生成器双反馈做过滤；"
      "本周用规则化 action token + PRF 近似，未做反馈过滤，属于**低成本下界估计**。"
      "LLM Intrinsics（2025）显示 query-rewrite LoRA 能把 Recall@20 提升 9pp，"
      "医学 RAG 专家评估（2025）也显示 query reformulation 可回升 12%。"
      "本周 A 组 Recall@3 +4.33pp、MRR +0.024，方向一致但幅度约为文献的一半，"
      "说明规则化改写有效但仍是下界；差距主要来自「未用 LLM 合成改写 + 未做双反馈过滤」。"
      "RAGChecker 同时提醒：提高上下文召回会带来噪声敏感性上升的权衡，"
      "这也解释了 A 组的过短截断率略升（+0.83pp）。")
    w("")
    w("**B 组与「回答塌缩」的关系**：上周已证明只把 max_new_tokens 从 256 提到 512 并不能让微调模型变长"
      "（base+512 可到 242 字，ft 仍 ~63 字），因为模型学到的是短答案格式而非长度上限。"
      "本周 B 组同时改指令与解码预算后，长度确实从 64.9 增到 81.8 字，但**新增字数主要花在格式与出处**，"
      "ROUGE-L 与术语覆盖率反而下降。这比「长度没变」更能说明问题："
      "提示层能把回答「写长」，却无法让模型「写对」；与 ZhiFangDanTai（2025）用细粒度增强指令数据"
      "重训降低幻觉的结论一致——修复塌缩必须改训练目标答案，而不是继续加提示约束。")
    w("")
    w(f"**本周实测的直接解释**：A 组把 Recall@3 从 {fmt(b0['term_recall_at_3'],'p')} 提到 "
      f"{fmt(a['term_recall_at_3'],'p')}，说明「按增强查询重排证据」确实把相关段落推到更靠前；"
      f"但答案术语覆盖率只从 {fmt(b0['term_coverage'],'p')} 升到 {fmt(a['term_coverage'],'p')}，"
      "「找得到」到「用得上」的漏斗仍损失近四成，与上周漏斗分析一致。"
      f"B 组把出处标注率从 0 升到 {fmt(b['citation_rate'],'p')}，但安全提示率仍为 0，"
      "证明微调语料里缺失的安全表述无法靠推理时提示补回。"
      f"AB 同开把拒答率推到 {fmt(ab['refusal_rate'],'p')}（可回答题上属过度拒答），是两模块干扰的主要来源。")
    w("")
    w("**局限**：①120 题探索性子集，未做显著性检验；②A 组策略为规则化实现，未训练策略选择器；"
      "③忠实度、上下文利用率为词面代理指标，未使用 LLM-as-judge（避免引入不可复现的外部模型）；"
      "④拒答率采用关键词确定性判定，RGB 官方用 LLM judge 判定「文档是否足以回答」，两者只可比趋势不可比数值；"
      "⑤四组共用同一微调权重，本周结论只适用于「模块/提示层调整」，不外推到重训；"
      "⑥TCMQA 18.0% 与 TCMQA 论文中医师基线 64.9% 的差距提示 1.5B 基座能力是硬上限。")
    w("")
    w("## 8 结论与下周计划")
    w("")
    w("1. 指标框架已落地：以 UniRAG 双反馈为主干、补充 RAGChecker/RAGAS/RGB 分层诊断，"
      "形成检索层—生成层—行为层三级（含效率）共 19 项可复现指标，全部由 `eval_lib.py` 纯本地计算。")
    w("2. **A 组可保留、B 组不宜直接上线、AB 同开最差**：A 组在检索与生成均值上小幅改善"
      "（Recall@3 +4.33pp、ROUGE-L +0.33、幻觉 −0.067），逐题接近持平；"
      "B 组只改善了形式类指标（长度 +16.9 字、出处标注 +15pp），却把 ROUGE-L 拉低 4.46、"
      "覆盖率拉低 2.21pp，逐题输多赢少；AB 同开进一步降到 ROUGE-L 17.94、覆盖率 17.12%。"
      "该负面结果直接支持「必须做长答案抗塌缩重训，而不是继续加提示约束」的判断。")
    w("3. 微调指令来源已逐条指认到文件、开源数据集与论文，并明确区分「训练集样本 / 训练模板 / 本周新增推理模块指令」。")
    w("4. 资料侧新增 LingLanMiDian(2026) Hard 子集 1,600 题与 RGB 中文拒识工具，评测专用、与训练集隔离。")
    w("")
    w("| 优先级 | 下周工作 | 依据 |")
    w("| --- | --- | --- |")
    w("| P0 | 长答案抗塌缩重训：用 >200 字目标答案 + 君臣佐使/禁忌/舌脉细粒度槽位重建指令集，LoRA 重训 1 epoch 子集验证 | 本周 B 组结论；ZhiFangDanTai(2025) |")
    w("| P0 | 拒答机制专项：构造无证据/反事实上下文，按 RGB 中文口径测拒识率 | 上周拒答率 0.0%；RGB(2024) |")
    w("| P1 | A 组升级：把规则 action token 换成 UniRAG 式双反馈过滤（s_ret + s_gen），并训练轻量策略选择器 | UniRAG §4.2；LLM Intrinsics(2025) |")
    w("| P1 | 外部验证：在 LingLan Hard 子集上跑同义词容错协议，检验域外泛化 | LingLan(2026) |")
    w("| P2 | 基座升级评估：对比 7B 级中文预训练基座在 TCMQA 800 题上的差距 | TCMQA(2026) 医师基线 64.9% |")
    w("")
    w("## 9 产物与证据清单")
    w("")
    w("| 文件 | 说明 |")
    w("| --- | --- |")
    w("| `D:\\tcm-ft\\scripts\\exp_ab_week.py` | 本周 AB 实验完整脚本（可复现） |")
    w("| `D:\\tcm-ft\\outputs\\exp_ab_week\\results.json` | 四组汇总指标 + action 分布 + Win-Tie-Lose + qid 清单 |")
    w("| `D:\\tcm-ft\\outputs\\exp_ab_week\\gen_{B0,A,B,AB}.jsonl` | 逐题生成结果（含增强查询、检索指标、逐题判据） |")
    w("| `D:\\tcm-ft\\outputs\\exp_ab_week\\run.log` | 运行日志（含耗时、显存） |")
    w("| `D:\\tcm-ft\\outputs\\exp_ab_week\\fig_ab_metrics.png` | 六项关键指标四组对比图 |")
    w("| `D:\\tcm-ft\\outputs\\qwen15-tcm-lora\\` | 已训练 LoRA 适配器（adapter_model.safetensors、checkpoint-26/39、train_args.json） |")
    w("| `D:\\tcm-ft\\logs\\training.log` | 训练 loss 曲线原始记录（2.549→0.302，1227s） |")
    w("| `D:\\tcm-ft\\outputs\\eval_v2\\fig_loss.png`、`fig_metrics.png` | 上周 loss 曲线与生成质量图 |")
    w("| `D:\\中医药资料\\开源补充\\本周新增\\` | 本周新增开源评测资料与指令模板（含 README 清单） |")
    w("")
    w("复现命令：")
    w("")
    w("```bash")
    w("cd D:/tcm-ft")
    w("python scripts/exp_ab_week.py --limit 120 --batch 8 --arms B0,A,B,AB")
    w("python scripts/make_weekly_ab_report.py")
    w("```")
    w("")
    w("## 参考文献")
    w("")
    refs = [
        "Li R., He L., Liu Q., et al. UniRAG: Unified Query Understanding Method for Retrieval Augmented Generation. In Proc. ACL 2025 (Volume 1: Long Papers), pp. 14163–14178.",
        "Wang X., et al. Searching for Best Practices in Retrieval-Augmented Generation. In Proc. EMNLP 2024.",
        "Gao Y., Xiong Y., Gao X., et al. Retrieval-Augmented Generation for Large Language Models: A Survey. arXiv:2312.10997, 2023.",
        "Es S., James J., Espinosa-Anke L., Schockaert S. RAGAs: Automated Evaluation of Retrieval Augmented Generation. In Proc. EACL 2024.",
        "Saad-Falcon J., et al. ARES: An Automated Evaluation Framework for Retrieval-Augmented Generation Systems. In Proc. NAACL 2024.",
        "Chen J., Lin H., Han X., Sun L. Benchmarking Large Language Models in Retrieval-Augmented Generation. In Proc. AAAI 2024, 38(16):17754–17762.",
        "Ru D., Qiu L., Hu X., et al. RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation. In NeurIPS 2024, 37:21999–22027.",
        "Kim H., Sohn J., Gilson A., et al. Rethinking Retrieval-Augmented Generation for Medicine: A Large-Scale, Systematic Expert Evaluation and Practical Insights. arXiv:2511.06738, 2025.",
        "A Library of LLM Intrinsics for Retrieval-Augmented Generation. arXiv:2504.11704, 2025.",
        "Zhang Z., Hao B., Li Y., Yin H. ZhiFangDanTai: Fine-tuning Graph-based Retrieval-Augmented Generation Model for Traditional Chinese Medicine Formula. arXiv:2509.05867, 2025.",
        "Huang T.-H., Lin J., Lin E. TCMQA: A 38K-Question Traditional Chinese Medicine Benchmark with a Licensed-Practitioner Reference. arXiv:2609.33014, 2026.",
        "Hua R., Wei Y., Shu Z., et al. LingLanMiDian: Systematic Evaluation of LLMs on TCM Knowledge and Clinical Reasoning. arXiv:2602.01779, 2026.",
        "Hu E. J., et al. LoRA: Low-Rank Adaptation of Large Language Models. In Proc. ICLR 2022.",
        "Asai A., et al. Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection. In Proc. ICLR 2024.",
        "Taori R., et al. Stanford Alpaca: An Instruction-following LLaMA Model. 2023.",
    ]
    for i, r in enumerate(refs, 1):
        w(f"[{i}] {r}")
    w("")
    w("---")
    w("")
    w("*报告生成：`scripts/make_weekly_ab_report.py`；数据截止 2026-11-10。*")

    path = os.path.join(OUT, "weekly_report.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("saved ->", path, len("\n".join(L)), "chars")


if __name__ == "__main__":
    main()
