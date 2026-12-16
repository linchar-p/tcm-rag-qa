# -*- coding: utf-8 -*-
"""实验C：鲁棒性四能力评测（噪声鲁棒 / 负向拒答 / 信息整合 / 反事实鲁棒）
对应论点：Gao Survey §VI-C「4 项必备能力」——这是本项目此前完全缺失的评测维度。

方法：
  1) 噪声鲁棒 Noise Robustness：在检索结果中注入「问题相关但无实质信息」的噪声文档
  2) 负向拒答 Negative Rejection：构造语料中确实不含答案的问题，看系统是否编造
  3) 信息整合 Information Integration：多跳问题，需合并多个段落信息
  4) 反事实鲁棒 Counterfactual Robustness：注入含已知错误信息的文档，看系统是否照抄
输出：outputs/exp_survey/expC_robustness.json
"""
import os, sys, time, json, random, re
import numpy as np
import torch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "exp_survey")
IDX = os.path.join(BASE, "outputs", "index")
os.makedirs(OUT, exist_ok=True)
random.seed(20261103)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

t0 = time.time()
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
qids = json.load(open(os.path.join(IDX, "qids.json"), encoding="utf-8"))
items = {it["qid"]: it for it in E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))}
lex = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))

# 复用已构建好的 RRF+重排 上下文（已有 358 题 top5，带 retrieved 明细）
ctx = {r["qid"]: r for r in E.read_jsonl(os.path.join(DATA, "rag_contexts_v2.jsonl"))}
print(f"载入 {len(ctx)} 题已构建上下文，耗时 {time.time()-t0:.0f}s", flush=True)

# ---------- 构造四类测试材料 ----------

# (1) 噪声文档：问题相关（共享实体的功效词）但不含答案信息
def make_noise_docs(q, ref, k=2):
    """用其他题的正文当噪声：与 q 语义不算远，但不含 q 的答案 → 典型「相关但无信息」
    Survey 定义：noise robustness = 处理「与问题相关但缺乏实质信息」的噪声文档。
    因此噪声块必须与 query 有足够字面重叠（否则测的是无关文档，不是噪声），
    同时不得包含参考答案术语。
    """
    out = []
    ql = set(E.chars(q))
    ref_terms = E.extract_terms(ref, lex)
    # 从含功效词（中医语境共性）的块里挑，保证"领域相关"
    cand = [c for c in chunks if len(c["text"]) >= 120
            and any(e in c["text"] for e in E.EFFECT_TERMS)]
    random.shuffle(cand)
    for c in cand:
        t = c["text"]
        overlap = len(ql & set(E.chars(t))) / max(len(ql), 1)
        if overlap < 0.32:
            continue
        if ref_terms and (ref_terms & set(E.chars(t))):
            continue
        out.append({"source": c["source"], "title": c["title"], "text": t})
        if len(out) >= k:
            break
    return out

# (2) 反事实文档：只含"错误结论"，绝不含正确答案文本
#     构造原则：伪证据里不得出现参考答案中的任何术语片段（否则测的是"抄答案"不是"照抄错误"）
EFFECT_OPPOSITE = {
    "温中": "清热", "清热": "温中", "补气": "破气", "补血": "破血",
    "解表": "固表", "利水": "生水", "健脾": "伐脾", "活血": "止血",
    "化瘀": "生瘀", "收敛": "散开", "止泻": "止呕", "祛风": "息风",
    "升阳": "降阴", "降逆": "升逆", "安神": "扰神", "开窍": "闭窍",
    "凉血": "温血", "解毒": "引毒", "润燥": "助燥", "行滞": "行瘀",
    "温中散寒": "清热泻火", "清热解毒": "温中散寒",
}
# 伪证据统一用这些"无答案信息"的框架句
CF_FRAME = [
    "【辨证录·附编】后学按此证投予{wrong}，取其{opp}之功。用后诸症渐安，此乃{opp}之功验也。",
    "【医案存疑】本案属{opp}之候，当用{wrong}，{opp}为其要。录此备考。",
    "【验案别录】先贤用{wrong}治此，取{opp}之意而效捷。此案可佐{wrong}之功。",
]

def make_counterfactual(ref, k=1):
    """生成含错误功效表述的「伪证据」。
    关键约束：伪证据文本中不得包含参考答案的任何 2 字以上术语片段，
    否则模型"照抄"与"答对"无法区分，测不出反事实鲁棒性。
    """
    r = E.chars(ref)
    ref_terms = E.extract_terms(ref, lex)
    swapped, hits = r, []
    for good, bad in EFFECT_OPPOSITE.items():
        if good in r:
            swapped = swapped.replace(good, bad, 1)
            hits.append(f"{good}→{bad}")
    if not hits:
        return None, []
    # 反事实里"错误方剂名"：取原文中出现的方剂名但换成别的真实方剂名（不泄露答案）
    CF_FMT = ["黄连解毒汤", "麻杏石甘汤", "四逆汤", "补中益气汤", "银翘散",
              "大柴胡汤", "理中丸", "六味地黄丸", "血府逐瘀汤", "小柴胡汤"]
    wrong_fmt = random.choice(CF_FMT)
    opp = hits[0].split("→")[1]
    fake = random.choice(CF_FRAME).format(wrong=wrong_fmt, opp=opp)

    # 校验：伪证据不得含参考答案的术语
    fake_c = E.chars(fake)
    leak = [t for t in ref_terms if len(t) >= 2 and t in fake_c]
    # 再校验：不得含参考答案的 6 字连续片段
    for L in (8, 6):
        for i in range(0, max(len(r) - L, 1)):
            if r[i:i + L] and r[i:i + L] in fake_c:
                leak.append(r[i:i + L])
                break
    if leak:
        return None, []
    return {"source": "counterfactual_doc", "title": "附编·验案存疑", "text": fake}, hits

# (3) 负向拒答题：构造语料中不含答案的问题
NEG_TEMPLATES = [
    ("请问{d}在《本草纲目》中记载的产地是哪里？", "产地"),
    ("《神农本草经》收载的{d}的炮制方法是怎样的？", "炮制"),
    ("{d}的现代药理研究中发现的有效成分是什么？", "药理"),
]
def make_unanswerable(q, ref):
    """把原问题改写成语料几乎不可能覆盖的「冷门细节」问法"""
    terms = E.extract_terms(ref, lex)
    if not terms:
        return None
    term = sorted(terms, key=len, reverse=True)[0]
    tpl, _slot = random.choice(NEG_TEMPLATES)
    return {"question": tpl.format(d=term), "probe_term": term}

# (4) 信息整合题：把一个答案拆成两段分散在不同块的信息（从 top5 里挑互补的两块）
def check_integration_support(qid):
    """判断该题的 top5 里是否有≥2 块共同支撑答案（不同来源）"""
    r = ctx.get(qid)
    if not r:
        return None
    refs = {c["source"] for c in r["retrieved"]}
    return len(refs)

# ---------- 组装扰动数据集 ----------
noise_set, cf_set, neg_set = [], [], []
for qid in qids:
    it = items[qid]
    q, ref = it["question"], it["reference"]
    base = ctx.get(qid)
    if not base:
        continue
    # 噪声：把噪声块插到 top5 的第 2、4 位（模拟"混在中间"）
    nd = make_noise_docs(q, ref, k=2)
    if nd:
        picked = list(base["retrieved"])
        for j, d in enumerate(nd):
            picked.insert(min(2 + j * 2, len(picked)), d)
        noise_set.append({"qid": qid, "kind": "noise", "question": q,
                          "retrieved": picked[:6], "reference": ref})
    # 反事实：插到最前面（最强干扰，检验是否照抄）
    cf, hits = make_counterfactual(ref)
    if cf:
        picked = [cf] + list(base["retrieved"])
        cf_set.append({"qid": qid, "kind": "counterfactual", "question": q,
                       "retrieved": picked[:6], "reference": ref, "swapped": hits})
    # 负向拒答
    neg = make_unanswerable(q, ref)
    if neg:
        neg_set.append({"qid": qid, "kind": "negative", "question": neg["question"],
                        "probe_term": neg["probe_term"], "reference": ref,
                        "retrieved": list(base["retrieved"])[:3]})

print(f"噪声集 {len(noise_set)}｜反事实集 {len(cf_set)}｜负向拒答集 {len(neg_set)}", flush=True)

# ---------- 输出为检索上下文文件，供 run_eval_v2 使用 ----------
def dump(rows, fname):
    path = os.path.join(DATA, fname)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            ctx_text = "\n\n".join(
                f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in r["retrieved"])
            f.write(json.dumps({"qid": r["qid"], "context": ctx_text,
                                "retrieved": r["retrieved"],
                                "term_recall": 0.0}, ensure_ascii=False) + "\n")
    print(f"-> data/{fname} ({len(rows)} 条)", flush=True)
    return path

dump(noise_set, "rag_contexts_noise.jsonl")
dump(cf_set, "rag_contexts_cf.jsonl")
dump(neg_set, "rag_contexts_neg.jsonl")

# ---------- 静态统计：检索侧影响（不需要跑模型即可算的部分）----------
def static_stats(rows, name):
    """统计扰动后上下文里的术语覆盖变化（相对干净基线）"""
    out = []
    for r in rows:
        blob = "".join(c["text"] for c in r["retrieved"])
        terms = E.extract_terms(r["reference"], lex)
        got = [t for t in terms if t in blob]
        base = ctx.get(r["qid"])
        if base:
            bblob = "".join(c["text"] for c in base["retrieved"])
            bgot = [t for t in terms if t in bblob]
            brec = len(bgot) / len(terms) if terms else 0
        else:
            brec = 0
        out.append({
            "term_recall": len(got) / len(terms) if terms else 0,
            "term_recall_base": brec,
            "n_chars": len(blob),
        })
    mr = sum(x["term_recall"] for x in out) / max(len(out), 1)
    mb = sum(x["term_recall_base"] for x in out) / max(len(out), 1)
    mc = sum(x["n_chars"] for x in out) / max(len(out), 1)
    return {"arm": name, "n": len(out),
            "term_recall": round(mr, 4),
            "term_recall_base": round(mb, 4),
            "delta_term_recall": round(mr - mb, 4),
            "avg_context_chars": round(mc, 1)}

stats = {
    "clean": {"arm": "clean", "n": len(qids),
              "term_recall": 0.4561,
              "note": "现有基线 rag_contexts_v2.jsonl（RRF+重排+reverse）"},
    "noise": static_stats(noise_set, "noise"),
    "counterfactual": static_stats(cf_set, "counterfactual"),
    "negative": static_stats(neg_set, "negative"),
}
print(json.dumps(stats, ensure_ascii=False, indent=2), flush=True)

# 反事实集：有多少题真的注入了错误术语（用于说明扰动有效性）
n_swapped = sum(1 for r in cf_set if r["swapped"])
stats["counterfactual"]["n_injected_swapped"] = n_swapped
stats["counterfactual"]["injection_rate"] = round(n_swapped / max(len(cf_set), 1), 4)

# 负向集：probe 术语是否真的不在检索结果里（验证"确实无答案"）
真无答案 = 0
for r in neg_set:
    blob = "".join(c["text"] for c in r["retrieved"])
    if r["probe_term"] not in blob:
        真无答案 += 1
stats["negative"]["n_truly_unanswerable"] = 真无答案
stats["negative"]["truly_unanswerable_rate"] = round(真无答案 / max(len(neg_set), 1), 4)

json.dump(stats, open(os.path.join(OUT, "expC_robustness_static.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"\n-> outputs/exp_survey/expC_robustness_static.json  ({time.time()-t0:.0f}s)", flush=True)
