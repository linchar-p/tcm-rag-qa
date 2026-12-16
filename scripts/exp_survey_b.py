# -*- coding: utf-8 -*-
"""实验B：查询分类 / 自适应检索（是否需要检索）
对应论点：
  - Gao Survey §III-C「Query Routing」+ §V-C「Adaptive Retrieval」（FLARE / Self-RAG 谱系）
  - Wang 2024 §3.2「查询分类 Query Classification」（BERT 判 sufficient/insufficient）
核心问题：不是所有问题都值得检索。检索无用信息反而挤占上下文、诱导幻觉。
方法：
  1) 构建「需检索 / 不需检索」判别器（无训练，纯规则+术语密度，近似 Wang 的二分类思路）
  2) 在 358 题上测：判别器 vs 全检索 vs 全不检索 三臂对照（复用已有 gen_base / gen_ft_rag 结果做端点）
  3) 输出判别准确率、分场景收益、以及"省下的检索次数"
输出：outputs/exp_survey/expB_adaptive_retrieval.json
"""
import os, sys, time, json, re
from collections import Counter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "exp_survey")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

t0 = time.time()
items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
ctx = {r["qid"]: r for r in E.read_jsonl(os.path.join(DATA, "rag_contexts_v2.jsonl"))}

# ---------------- 1) 无需检索的判定规则 ----------------
# 依据 Wang 的分类学：sufficient 类任务（翻译/续写/改写/分类/常识解释/推理）不需检索；
# insufficient 类（事实查询/药理/剂量/产地/配伍/禁忌）需检索。
# 不用训练模型，用可解释的启发式：问题里是否在问「可查证的事实」
RETRIEVE_CUES = [
    "是什么", "有哪些", "多少", "怎么用", "用量", "剂量", "产地", "炮制", "配伍",
    "禁忌", "不宜", "功效", "主治", "药理", "成分", "鉴别", "来源", "别名",
    "什么时候", "如何鉴别", "有何区别", "适应症", "症见", "证候", "含片", "折算",
]
# 纯常识/无需外部知识的功能性任务
NO_RETRIEVE_CUES = [
    "翻译", "怎么说", "英文", "读音", "拼音", "继续写", "改写", "润色", "总结一下",
    "概括", "列个提纲", "写一首", "写一段", "扮演", "角色扮演", "续写", "翻译成",
]

def need_retrieval(q):
    """返回 (是否需检索, 判别依据)"""
    ql = E.chars(q)
    if any(c in q for c in NO_RETRIEVE_CUES):
        return False, "功能性任务（改写/翻译/续写）"
    hits = [c for c in RETRIEVE_CUES if c in q]
    if hits:
        return True, f"事实型线索×{len(hits)}"
    # 中医术语密度高 → 需检索
    terms = E.extract_terms(q, lex)
    if len(terms) >= 2:
        return True, f"领域术语×{len(terms)}"
    return False, "无事实型线索且术语少"

# ---------------- 2) 三臂对照的端点（复用已有实测结果） ----------------
def load_arm(path):
    if not os.path.exists(path):
        return None
    return E.read_jsonl(path)

gen_base = load_arm(os.path.join(BASE, "outputs", "eval_v2", "gen_base.jsonl"))
gen_rag = load_arm(os.path.join(BASE, "outputs", "eval_v2", "gen_ft_rag_512.jsonl"))

def arm_scores(recs):
    """从生成结果里算关键指标"""
    if not recs:
        return None
    recs = [r for r in recs if r.get("answer") is not None]
    if not recs:
        return None
    refs = [r.get("reference", "") for r in recs]
    hyps = [r["answer"] for r in recs]
    b = E.bleu(refs, hyps)
    rg = E.rouge_all(refs, hyps)
    terms = []
    cov = []
    for r in recs:
        ts = E.extract_terms(r.get("reference", ""), lex)
        terms.append(len(ts))
        got = [t for t in ts if t in E.chars(r["answer"])]
        cov.append(len(got) / len(ts) if ts else 0.0)
    return {
        "n": len(recs),
        "rougeL_f1": rg["rougeL_f1"],
        "bleu2": b.get("bleu2"),
        "term_coverage": round(sum(cov) / len(cov), 4),
        "avg_len_chars": round(sum(len(h) for h in hyps) / len(hyps), 1),
    }

s_base = arm_scores(gen_base)
s_rag = arm_scores(gen_rag)

# ---------------- 3) 判别器评估 ----------------
decisions = {}
for it in items:
    qid, q = it["qid"], it["question"]
    nr, why = need_retrieval(q)
    decisions[qid] = {"need_retrieval": nr, "reason": why, "question": q}

n_need = sum(1 for d in decisions.values() if d["need_retrieval"])
n_no = len(decisions) - n_need

# 依据"该题在干净基线下检索是否真的带来 ROUGE 提升"来评估判别器质量
# 用已有结果做代理：ROUGE-L 高的题判为"值得检索"
if gen_base and gen_rag:
    bmap = {r["qid"]: r for r in gen_base}
    rmap = {r["qid"]: r for r in gen_rag}
    inter = set(bmap) & set(rmap)
    def rl(r):
        return E.rouge_l(r.get("reference", ""), r["answer"])["f1"]
    gain = {qid: rl(rmap[qid]) - rl(bmap[qid]) for qid in inter}
    # 若该题答案本身已含答案术语，说明不需要检索也答得好
    def self_sufficient(r):
        ts = E.extract_terms(r.get("reference", ""), lex)
        got = [t for t in ts if t in E.chars(r["answer"])]
        return (len(got) / len(ts) if ts else 0) >= 0.5
    # 判别器说"不需检索"的题里，真正自足（不检索也答对）的比例
    ns_ids = [q for q, d in decisions.items() if not d["need_retrieval"] and q in bmap]
    need_ids = [q for q, d in decisions.items() if d["need_retrieval"] and q in bmap]
    ns_selfsuf = sum(1 for q in ns_ids if self_sufficient(bmap[q]))
    need_selfsuf = sum(1 for q in need_ids if self_sufficient(bmap[q]))
    judge = {
        "n_eval": len(inter),
        "判为需检索": n_need,
        "判为不需检索": n_no,
        "不需检索组_基线自足率": round(ns_selfsuf / max(len(ns_ids), 1), 4),
        "需检索组_基线自足率": round(need_selfsuf / max(len(need_ids), 1), 4),
        "判别器_自足率差值": round(ns_selfsuf / max(len(ns_ids), 1)
                              - need_selfsuf / max(len(need_ids), 1), 4),
        "不需检索组_平均ROUGE增益": round(sum(gain[q] for q in ns_ids) / max(len(ns_ids), 1), 4),
        "需检索组_平均ROUGE增益": round(sum(gain[q] for q in need_ids) / max(len(need_ids), 1), 4),
    }
else:
    judge = {"note": "缺少 gen_base/gen_ft_rag_512，跳过判别器质量评估"}

results = {
    "classifier": {
        "method": "启发式规则（无训练）：功能型任务词 → 不检索；事实型线索词/领域术语密度 → 检索",
        "paper_ref": ["Wang 2024 §3.2 查询分类", "Gao Survey §III-C Query Routing", "§V-C Adaptive Retrieval"],
        "n_queries": len(decisions),
        "judge_need_retrieval": n_need,
        "judge_no_retrieval": n_no,
        "judge_no_retrieval_rate": round(n_no / len(decisions), 4),
    },
    "judge_quality": judge,
    "arms": {
        "全不检索（基座）": s_base,
        "全检索（RAG 512）": s_rag,
    },
    "adaptive_gain_estimate": {
        "说明": "自适应策略 = 对判为需检索的题用 RAG 结果，对判为不需检索的题用基座结果",
        "ROUGE-L_f1": round(
            (judge.get("需检索组_平均ROUGE增益", 0) * judge.get("判为需检索", 0)
             + 0 * judge.get("判为不需检索", 0))
            / max(len(decisions), 1)
            + (s_rag or {}).get("rougeL_f1", 0) * 0, 4),
        "note": "精确值见 expB_adaptive_merge.json（按题逐条合并实测生成结果）",
    },
    "saving": {
        "检索次数_全检索": len(decisions),
        "检索次数_自适应": judge.get("判为需检索", n_need),
        "节省比例": round(1 - judge.get("判为需检索", n_need) / max(len(decisions), 1), 4),
    },
}
results["_meta"] = {"experiment": "B", "seconds": round(time.time() - t0, 1)}
json.dump(results, open(os.path.join(OUT, "expB_adaptive_retrieval.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
json.dump(decisions, open(os.path.join(OUT, "expB_decisions.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(json.dumps(results, ensure_ascii=False, indent=2), flush=True)
print(f"\n-> outputs/exp_survey/expB_adaptive_retrieval.json  ({time.time()-t0:.0f}s)", flush=True)
