# -*- coding: utf-8 -*-
"""本周 AB 两组模块消融实验（2026-11-10）

指标框架：以 UniRAG (Li et al., ACL 2025) 的「检索反馈 s_ret / 生成反馈 s_gen /
端到端 Accuracy / 策略 Win-Tie-Lose」为主干，叠加 RAGChecker、RAGAS、RGB 的分层指标。

两组模块（均为模块级消融，权重固定，不重训）：
  A 组 查询理解模块（对齐 UniRAG Stage-1 / 附录 D Table 6-8）
       A_off：原查询 + 现 v2 检索段落顺序
       A_on ：action token 策略选择(<Paraphrase>/<Expand>/<Original>) + 术语扩展
              + 候选段落重排 + 规范化检索式注入 prompt
  B 组 生成端结构化指令模块（对齐 UniRAG Stage-2 / RAGAS / RGB）
       B_off：原 RAG_SYSTEM + max_new_tokens=256
       B_on ：分点/出处/拒答/安全/长度约束指令 + max_new_tokens=512

2x2 共四个 arm：B0(A_off B_off), A, B, AB。

用法：
  python scripts/exp_ab_week.py --limit 8          # 冒烟测试
  python scripts/exp_ab_week.py --limit 120 --batch 8
"""
import argparse
import json
import os
import random
import re
import sys
import time
from collections import Counter

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "exp_ab_week")
MODEL = os.path.join(BASE, "outputs", "qwen25-tcm-lora-merged")

# ---------------- 指令模板（来源见报告第 5 节） ----------------
SYS_BASE = ("你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，"
            "资料中没有的内容不要编造；引用时注明出处。")

SYS_B = ("你是专业的中医药领域智能问答助手。请严格依据【参考资料】作答，并遵守以下要求：\n"
         "1) 分点作答，总长度不少于 150 字，完整覆盖问题涉及的性味、归经、功效、主治、配伍、用法与禁忌；\n"
         "2) 每个要点后标注出处，格式如【来源·篇名】；\n"
         "3) 资料未覆盖的内容不要编造；若资料不足以回答，明确输出「资料不足，无法回答」并说明缺少哪类证据；\n"
         "4) 涉及用药、剂量、禁忌时，须提示「请在医师辨证指导下使用」；\n"
         "5) 不复述问题，不输出无关内容。")

FILLER = ["请问", "一下", "能不能", "可否", "我想知道", "麻烦", "告诉我", "的呢", "的吗"]

# 拒答 / 出处 / 安全 标记（RGB negative rejection + 医疗安全）
REFUSAL_PAT = ["资料不足", "无法回答", "不能确定", "未提及", "没有提供", "不足以"]
CITE_PAT = re.compile(r"【来源|【出处|据《|参考《|资料[·・]")
SAFE_PAT = ["辨证指导下", "遵医嘱", "请咨询", "医师指导", "专业医师"]


def choose_action(question, q_terms):
    """UniRAG 式 action token：规则化实现，避免调用额外 LLM。"""
    if len(E.chars(question)) < 12 or len(q_terms) == 0:
        return "<Expand>"
    if len(q_terms) >= 2:
        return "<Paraphrase>"
    return "<Original>"


def augment_query(question, q_terms, retrieved, action, lexicon):
    """生成增强查询。Expand 用伪相关反馈（PRF）从已检索段落取高频术语，
    全程不接触参考答案，杜绝标签泄漏。"""
    if action == "<Original>":
        return question, []
    if action == "<Paraphrase>":
        s = question
        for w in FILLER:
            s = s.replace(w, "")
        s = re.sub(r"[？?。！!，,、\s]+", " ", s).strip()
        return (s + " " + " ".join(sorted(q_terms)[:6])).strip(), []
    # <Expand>: PRF
    blob = "".join(c.get("text", "") for c in retrieved[:2])
    cnt = Counter()
    for t in lexicon:
        if len(t) >= 2 and t in blob and t not in q_terms:
            cnt[t] = blob.count(t)
    extra = [t for t, _ in cnt.most_common(6)]
    return (question + " " + " ".join(extra)).strip(), extra


def rerank(retrieved, enhanced_q, lexicon):
    """按增强查询的术语覆盖度对 5 个候选段落重排（稳定排序，平分保留原序）。"""
    terms = E.extract_terms(enhanced_q, lexicon)
    scored = []
    for i, c in enumerate(retrieved):
        txt = c.get("text", "")
        hit = sum(1 for t in terms if t in txt)
        scored.append((-hit, i, c))
    scored.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in scored]


def build_context(chunks):
    return "\n\n".join(
        f"【{c.get('source', 'kb')}·{str(c.get('title', ''))[:24]}】{c.get('text', '')}"
        for c in chunks)


def retrieval_metrics(retrieved, ref_terms, k=3):
    """UniRAG s_ret=1/rank 的直接对应：MRR / Recall@k / Hit@k。"""
    if not ref_terms:
        return {"hit_at_k": 0.0, "term_recall_at_k": 0.0, "mrr": 0.0}
    seen, first, per_chunk = set(), 0, []
    for i, c in enumerate(retrieved, 1):
        txt = c.get("text", "")
        got = {t for t in ref_terms if t in txt}
        per_chunk.append(got)
        if got and first == 0:
            first = i
        seen |= got
    top = set()
    for g in per_chunk[:k]:
        top |= g
    return {"hit_at_k": round(float(bool(top)), 4),
            "term_recall_at_k": round(len(top) / len(ref_terms), 4),
            "mrr": round(1.0 / first, 4) if first else 0.0}


def summarize(recs, lexicon):
    refs = [r["reference"] for r in recs]
    hyps = [r["answer"] for r in recs]
    m = {k: v for k, v in E.bleu(refs, hyps).items() if k.startswith("bleu")}
    m.update(E.rouge_all(refs, hyps))
    cov, hal, rep, lratio, lens = [], [], [], [], []
    trunc = refusal = cite = safety = 0
    ctx_recall, mrr, hit3 = [], [], []
    faithful, ctx_util = [], []
    for r in recs:
        ref, ans, ctx = r["reference"], r["answer"], r.get("context", "")
        rt = E.extract_terms(ref, lexicon)
        cov.append(E.coverage(rt, ans, lexicon))
        h = E.hallucination_terms(ans, ref, lexicon, ctx)
        hal.append(len(h))
        rep.append(E.repetition_ratio(ans, 4))
        lens.append(len(E.chars(ans)))
        rl = len(E.chars(ans)) / max(len(E.chars(ref)), 1)
        lratio.append(rl)
        if rl < 0.25:
            trunc += 1
        if any(p in ans for p in REFUSAL_PAT):
            refusal += 1
        if CITE_PAT.search(ans):
            cite += 1
        if any(p in ans for p in SAFE_PAT):
            safety += 1
        rm = r["retr"]
        ctx_recall.append(rm["term_recall_at_k"])
        mrr.append(rm["mrr"])
        hit3.append(rm["hit_at_k"])
        # RAGAS faithfulness 的可计算代理：答案中领域术语被上下文支撑的比例
        at = E.extract_terms(ans, lexicon)
        faithful.append(sum(1 for t in at if t in ctx) / max(len(at), 1))
        # RAGChecker context utilization：写进答案的术语 / 检索到的术语
        ctx_util.append(cov[-1] / max(rm["term_recall_at_5"], 1e-6))
    n = max(len(recs), 1)
    m.update({
        "n": len(recs),
        "rougeL_f1": m["rougeL_f1"],
        "term_coverage": round(sum(cov) / n, 4),
        "cov_ge50_rate": round(sum(1 for c in cov if c >= 0.5) / n, 4),
        "avg_len_chars": round(sum(lens) / n, 1),
        "len_ratio_vs_ref": round(sum(lratio) / n, 4),
        "truncated_ratio": round(trunc / n, 4),
        "halluc_per_answer": round(sum(hal) / n, 4),
        "answers_with_halluc": round(sum(1 for x in hal if x > 0) / n, 4),
        "repetition4_ratio": round(sum(rep) / n, 4),
        "safety_marker_rate": round(safety / n, 4),
        "citation_rate": round(cite / n, 4),
        "refusal_rate": round(refusal / n, 4),
        "faithfulness_proxy": round(sum(faithful) / n, 4),
        "context_utilization": round(min(1.0, sum(ctx_util) / n), 4),
        # 检索层（UniRAG s_ret 家族）
        "hit_at_3": round(sum(hit3) / n, 4),
        "term_recall_at_3": round(sum(ctx_recall) / n, 4),
        "mrr": round(sum(mrr) / n, 4),
        "avg_context_chars": round(sum(len(r.get("context", "")) for r in recs) / n, 1),
    })
    return m


@torch.no_grad()
def generate(model, tok, prompts, batch, max_new):
    outs = []
    for i in range(0, len(prompts), batch):
        chunk = prompts[i:i + batch]
        texts = [tok.apply_chat_template(
            [{"role": "system", "content": c["system"]},
             {"role": "user", "content": c["user"]}],
            tokenize=False, add_generation_prompt=True) for c in chunk]
        enc = tok(texts, return_tensors="pt", padding=True).to(model.device)
        t0 = time.time()
        gen = model.generate(**enc, max_new_tokens=max_new, do_sample=False,
                             repetition_penalty=1.1, pad_token_id=tok.pad_token_id)
        new = gen[:, enc["input_ids"].shape[1]:]
        for j in range(len(chunk)):
            outs.append({"answer": tok.decode(new[j], skip_special_tokens=True),
                         "sec": round((time.time() - t0) / len(chunk), 3)})
        print(f"    {min(i + batch, len(prompts))}/{len(prompts)}  "
              f"{time.time() - t0:.1f}s/批", flush=True)
    return outs


def composite(r):
    """UniRAG §7.3.1 Win-Tie-Lose 的复合判据：覆盖 + ROUGE-L - 幻觉 - 过短惩罚。"""
    return (r["term_coverage_q"] + r["rougeL_q"] / 100.0
            - 0.15 * r["halluc_q"] - 0.2 * (1 if r["trunc_q"] else 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--arms", default="B0,A,B,AB")
    ap.add_argument("--seed", type=int, default=20261110)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
    ctx = {r["qid"]: r for r in E.read_jsonl(os.path.join(DATA, "rag_contexts_v2.jsonl"))}
    lexicon = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    idx = sorted(random.Random(args.seed).sample(range(len(items)), min(args.limit, len(items))))
    items = [items[i] for i in idx]
    print(f"评测子集 {len(items)} 题 | 术语表 {len(lexicon)} | 模型 {MODEL}", flush=True)

    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16, device_map="auto", trust_remote_code=True)
    model.eval()
    model.config.use_cache = True

    results = {}
    for arm in [a.strip() for a in args.arms.split(",") if a.strip()]:
        A_on = arm in ("A", "AB")
        B_on = arm in ("B", "AB")
        print(f"\n===== ARM {arm} (A={'on' if A_on else 'off'}, "
              f"B={'on' if B_on else 'off'}) =====", flush=True)
        t0 = time.time()
        prompts, meta = [], []
        actions = Counter()
        for it in items:
            c = ctx.get(it["qid"], {})
            chunks = c.get("retrieved", [])[:5]
            q_terms = E.extract_terms(it["question"], lexicon)
            action, enhanced, extra = "<Original>", it["question"], []
            if A_on:
                action = choose_action(it["question"], q_terms)
                enhanced, extra = augment_query(it["question"], q_terms, chunks,
                                                action, lexicon)
                chunks = rerank(chunks, enhanced, lexicon)
            actions[action] += 1
            context = build_context(chunks)
            ref_terms = E.extract_terms(it["reference"], lexicon)
            rm = retrieval_metrics(chunks, ref_terms, k=3)
            rm["term_recall_at_5"] = retrieval_metrics(chunks, ref_terms, k=5)["term_recall_at_k"]
            user = f"【参考资料】\n{context}\n\n【问题】{it['question']}"
            if A_on:
                user = (f"【查询理解】策略：{action}；规范化检索式：{enhanced}\n" + user)
            prompts.append({"system": SYS_B if B_on else SYS_BASE, "user": user})
            meta.append({"qid": it["qid"], "question": it["question"],
                         "reference": it["reference"], "context": context,
                         "retr": rm, "action": action, "enhanced_query": enhanced,
                         "extra_terms": extra})
        outs = generate(model, tok, prompts, args.batch, 512 if B_on else 256)
        recs = []
        for m, o in zip(meta, outs):
            rec = dict(m)
            rec.update(o)
            rl = E.rouge_l(rec["reference"], rec["answer"])["f1"]
            rec["rougeL_q"] = rl
            rec["term_coverage_q"] = E.coverage(
                E.extract_terms(rec["reference"], lexicon), rec["answer"], lexicon)
            rec["halluc_q"] = len(E.hallucination_terms(
                rec["answer"], rec["reference"], lexicon, rec["context"]))
            rec["trunc_q"] = (len(E.chars(rec["answer"])) /
                              max(len(E.chars(rec["reference"])), 1)) < 0.25
            recs.append(rec)
        with open(os.path.join(OUT, f"gen_{arm}.jsonl"), "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps({k: v for k, v in r.items() if k != "context"},
                                   ensure_ascii=False) + "\n")
        summ = summarize(recs, lexicon)
        summ["A_module"] = "on" if A_on else "off"
        summ["B_module"] = "on" if B_on else "off"
        summ["max_new_tokens"] = 512 if B_on else 256
        summ["action_token_distribution"] = dict(actions)
        summ["wall_seconds"] = round(time.time() - t0, 1)
        summ["avg_sec_per_answer"] = round(sum(r["sec"] for r in recs) / max(len(recs), 1), 3)
        summ["peak_gpu_gb"] = round(torch.cuda.max_memory_allocated() / 1024 ** 3, 2)
        results[arm] = summ
        print(json.dumps({k: summ[k] for k in
                          ["rougeL_f1", "term_coverage", "avg_len_chars", "truncated_ratio",
                           "halluc_per_answer", "safety_marker_rate", "citation_rate",
                           "refusal_rate", "term_recall_at_3", "mrr", "wall_seconds"]},
                         ensure_ascii=False), flush=True)
        torch.cuda.empty_cache()

    # Win-Tie-Lose（UniRAG §7.3.1）：各 arm 对公共基线 B0 的逐题比较
    if "B0" in results:
        base = {r["qid"]: r for r in
                (json.loads(l) for l in open(os.path.join(OUT, "gen_B0.jsonl"), encoding="utf-8"))}
        for arm in results:
            if arm == "B0":
                continue
            w = t = l = 0
            for r in (json.loads(x) for x in open(os.path.join(OUT, f"gen_{arm}.jsonl"), encoding="utf-8")):
                b = base.get(r["qid"])
                if not b:
                    continue
                d = composite(r) - composite(b)
                if d > 0.02:
                    w += 1
                elif d < -0.02:
                    l += 1
                else:
                    t += 1
            n = max(w + t + l, 1)
            results[arm]["win_tie_lose"] = {"win": w, "tie": t, "lose": l,
                                            "win_rate": round(w / n, 4)}
    meta = {"date": "2026-11-10", "seed": args.seed, "n_items": len(items),
            "qids": [it["qid"] for it in items],
            "model": MODEL, "corpus": "data/rag_contexts_v2.jsonl",
            "framework": "UniRAG s_ret/s_gen + RAGChecker + RAGAS + RGB",
            "note": "模块级消融，模型权重固定；A=查询理解，B=生成端结构化指令"}
    with open(os.path.join(OUT, "results.json"), "w", encoding="utf-8") as f:
        json.dump({"_meta": meta, "arms": results}, f, ensure_ascii=False, indent=2)
    print("\nsaved ->", os.path.join(OUT, "results.json"), flush=True)


if __name__ == "__main__":
    main()
