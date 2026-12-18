# -*- coding: utf-8 -*-
"""诊断：当前指标离理论上限还有多少空间，瓶颈在哪一环。
只读现有逐题数据，不重新生成，不改任何实验文件。
"""
import os, sys, json, statistics
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import eval_lib as E

D = os.path.join(BASE, "outputs", "exp50", "detail")
files = {
    "base": "base.jsonl",
    "rag_only": "rag_only.jsonl",
    "ep3_ft_rag": "ep003_ft_rag.jsonl",
    "ep10_ft_rag": "ep010_ft_rag.jsonl",
}

def load(fn):
    return [json.loads(l) for l in open(os.path.join(D, fn), encoding="utf-8") if l.strip()]

lex = set(json.load(open(os.path.join(BASE, "data", "lexicon.json"), encoding="utf-8")))
rows = {k: load(v) for k, v in files.items()}
by_qid = {k: {r["qid"]: r for r in v} for k, v in rows.items()}
qids = sorted(by_qid["ep3_ft_rag"])

print("样本数:", len(qids), " 术语表大小:", len(lex))
print()

# ---- 1. 覆盖率的三段分解：参考术语数 / 上下文能提供的术语数 / 答案命中的术语数 ----
n_ref = []; n_ctx = []; n_ans = []; hit = []
room_ctx = []; room_gen = []
for q in qids:
    r3 = by_qid["ep3_ft_rag"][q]
    refs = E.extract_terms(r3["reference"], lex)
    # 检索召回官方口径：术语字符串直接出现在上下文文本里（与 X.retrieval_metrics 一致）
    ctx_text = r3.get("context", "") or ""
    ctxs = {t for t in refs if t in ctx_text}
    ans = E.extract_terms(r3["answer"], lex)
    h = refs & ans
    n_ref.append(len(refs)); n_ctx.append(len(refs & ctxs)); n_ans.append(len(ans)); hit.append(len(h))
    room_ctx.append(len(refs - ctxs))       # 检索没给到 → 生成无从命中
    room_gen.append(len((refs & ctxs) - ans))  # 检索给了但答案没用 → 生成可追回

def avg(x): return sum(x) / max(len(x), 1)
print("=== 覆盖率瓶颈分解（ep3 ft_rag，358题平均）===")
print("  参考术语数/题         : %.2f" % avg(n_ref))
print("  其中检索上下文已含     : %.2f  (%.1f%%)  ← 检索天花板" % (avg(n_ctx), 100*avg(n_ctx)/max(avg(n_ref),1)))
print("  实际答案命中           : %.2f  (%.1f%%)  ← 当前覆盖率" % (avg(hit), 100*avg(hit)/max(avg(n_ref),1)))
print("  ├ 检索没给到(不可追回) : %.2f  (%.1f%%)" % (avg(room_ctx), 100*avg(room_ctx)/max(avg(n_ref),1)))
print("  └ 给了但没用(可追回)   : %.2f  (%.1f%%)  ← 生成端改进空间" % (avg(room_gen), 100*avg(room_gen)/max(avg(n_ref),1)))
print()

# ---- 2. 答案术语冗余：答案里有多少术语根本不在参考里 ----
extra = [len(by_qid["ep3_ft_rag"][q] and (E.extract_terms(by_qid["ep3_ft_rag"][q]["answer"], lex) - E.extract_terms(by_qid["ep3_ft_rag"][q]["reference"], lex))) for q in qids]
print("=== 答案术语冗余 ===")
print("  答案术语数/题         : %.2f" % avg(n_ans))
print("  其中参考里没有的      : %.2f  (%.1f%%)" % (avg(extra), 100*avg(extra)/max(avg(n_ans),1)))
print()

# ---- 3. 长度对比：答案是否过短导致覆盖不足 ----
len_ans = [len(E.chars(by_qid["ep3_ft_rag"][q]["answer"])) for q in qids]
len_ref = [len(E.chars(by_qid["ep3_ft_rag"][q]["reference"])) for q in qids]
ratio = [a/max(r,1) for a, r in zip(len_ans, len_ref)]
print("=== 长度 ===")
print("  答案平均字数 %.1f / 参考平均字数 %.1f = %.2f" % (avg(len_ans), avg(len_ref), avg(ratio)))
print("  答案/参考 < 0.5 的题数: %d (%.1f%%)" % (sum(1 for x in ratio if x < 0.5), 100*sum(1 for x in ratio if x < 0.5)/len(ratio)))
print()

# ---- 4. 幻觉指标的支撑集合诊断：lexicon 是否让幻觉天然降不下去 ----
h_base = [by_qid["base"][q]["halluc_q"] for q in qids]
h_ep3 = [by_qid["ep3_ft_rag"][q]["halluc_q"] for q in qids]
print("=== 幻觉（每题无支撑术语数）===")
print("  base 平均 %.3f → ep3 ft_rag 平均 %.3f，降幅 %.1f%%" % (avg(h_base), avg(h_ep3), 100*(avg(h_base)-avg(h_ep3))/max(avg(h_base),1)))
print("  ep3 中幻觉=0 的题数: %d (%.1f%%)" % (sum(1 for x in h_ep3 if x==0), 100*sum(1 for x in h_ep3 if x==0)/len(h_ep3)))
print()

# ---- 5. 分题看：ep3 相对 base 覆盖率提升的分布 ----
d_cov = [by_qid["ep3_ft_rag"][q]["term_coverage_q"] - by_qid["base"][q]["term_coverage_q"] for q in qids]
pos = sum(1 for x in d_cov if x > 1e-9); neg = sum(1 for x in d_cov if x < -1e-9); zero = len(d_cov)-pos-neg
print("=== 覆盖率逐题变化（ep3 ft_rag − base）===")
print("  提升题数 %d (%.1f%%) / 下降 %d (%.1f%%) / 不变 %d (%.1f%%)" % (
    pos, 100*pos/len(qids), neg, 100*neg/len(qids), zero, 100*zero/len(qids)))
print("  平均提升 %.4f，中位数 %.4f" % (avg(d_cov), statistics.median(d_cov)))
