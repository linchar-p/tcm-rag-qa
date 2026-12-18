# -*- coding: utf-8 -*-
"""方向3离线评估：对已有逐题答案做「强制引用核验」，看四项指标怎么变。

不重训、不生成、不用 GPU——纯后处理已有 answer，重建指标对比。
输入 : outputs/exp50/detail/ep003_ft_rag.jsonl (358 题，含 answer/context/reference)
输出 : outputs/exp50/citation_enforce_eval.json

用法 : ./venv/Scripts/python.exe scripts/eval_citation_enforce.py --thresh 0.25
"""
import json, os, sys, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import citation_enforce as C

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DETAIL = os.path.join(BASE, "outputs", "exp50", "detail", "ep003_ft_rag.jsonl")
OUT = os.path.join(BASE, "outputs", "exp50", "citation_enforce_eval.json")


def metrics(recs, lex):
    refs = [r["reference"] for r in recs]
    hyps = [r["answer"] for r in recs]
    rouge = E.rouge_all(refs, hyps)["rougeL_f1"]
    cov, hal = [], []
    for r in recs:
        rt = E.extract_terms(r["reference"], lex)
        cov.append(E.coverage(rt, r["answer"], lex))
        hal.append(len(E.hallucination_terms(r["answer"], r["reference"], lex, r.get("context", ""))))
    n = max(len(recs), 1)
    return {"rougeL_f1": round(rouge, 4),
            "term_coverage": round(sum(cov) / n, 4),
            "halluc_per_answer": round(sum(hal) / n, 4),
            "avg_len": round(sum(len(E.chars(r["answer"])) for r in recs) / n, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--thresh", type=float, default=0.25,
                    help="保留参数以兼容旧命令；术语级核验实际不使用阈值")
    args = ap.parse_args()
    raw = json.load(open(os.path.join(BASE, "data", "lexicon.json"), encoding="utf-8"))
    lex = set(raw.keys()) if isinstance(raw, dict) else set(raw)
    rows = [json.loads(l) for l in open(DETAIL, encoding="utf-8") if l.strip()]
    before = metrics(rows, lex)

    kept_rows, n_drop_sent, n_drop_q = [], 0, 0
    for r in rows:
        new_ans, info = C.enforce(r["answer"], r.get("context", ""), lex)
        n_drop_sent += info["n_dropped"]
        if info["n_dropped"] > 0:
            n_drop_q += 1
        rr = dict(r); rr["answer"] = new_ans
        kept_rows.append(rr)
    after = metrics(kept_rows, lex)

    out = {
        "method": "term_level (harmless if any context term hit)", "n_questions": len(rows),
        "n_questions_modified": n_drop_q, "n_sentences_dropped": n_drop_sent,
        "before": before, "after": after,
        "delta": {k: round(after[k] - before[k], 4) for k in before},
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("=== 方向3 强制引用核验 离线评估（术语级） ===")
    print("删减: %d/%d 题被改动，共删 %d 句" % (n_drop_q, len(rows), n_drop_sent))
    print("%-16s %10s %10s %10s" % ("指标", "核验前", "核验后", "变化"))
    for k in ["term_coverage", "rougeL_f1", "halluc_per_answer", "avg_len"]:
        d = out["delta"][k]
        print("%-16s %10.4f %10.4f %+10.4f" % (k, before[k], after[k], d))
    print("\n结果:", OUT)


if __name__ == "__main__":
    main()
