# -*- coding: utf-8 -*-
"""方向3 配对显著性检验：核验后 vs 核验前（同 358 题逐题配对，B=10000）。

输出写入 outputs/exp50/citation_enforce_eval.json 的 sig 字段。
"""
import json, os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
import citation_enforce as C

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DETAIL = os.path.join(BASE, "outputs", "exp50", "detail", "ep003_ft_rag.jsonl")
OUT = os.path.join(BASE, "outputs", "exp50", "citation_enforce_eval.json")


def paired_bootstrap(diffs, seed=20261110, B=10000):
    obs = sum(diffs) / len(diffs) if diffs else 0.0
    rng = random.Random(seed)
    boots = []
    for _ in range(B):
        s = rng.choices(diffs, k=len(diffs))
        boots.append(sum(s) / len(s))
    boots.sort()
    lo, hi = boots[int(0.025 * B)], boots[int(0.975 * B) - 1]
    return {"obs": round(obs, 4), "ci95": [round(lo, 4), round(hi, 4)],
            "significant": not (lo <= 0 <= hi)}


def main():
    raw = json.load(open(os.path.join(BASE, "data", "lexicon.json"), encoding="utf-8"))
    lex = set(raw.keys()) if isinstance(raw, dict) else set(raw)
    rows = [json.loads(l) for l in open(DETAIL, encoding="utf-8") if l.strip()]

    d_cov, d_hal, d_rouge = [], [], []
    for r in rows:
        ref, ans, ctx = r["reference"], r["answer"], r.get("context", "")
        new, _ = C.enforce(ans, ctx, lex)
        rt = E.extract_terms(ref, lex)
        d_cov.append(E.coverage(rt, new, lex) - E.coverage(rt, ans, lex))
        d_hal.append(len(E.hallucination_terms(new, ref, lex, ctx)) -
                     len(E.hallucination_terms(ans, ref, lex, ctx)))
        d_rouge.append(E.rouge_l(ref, new)["f1"] - E.rouge_l(ref, ans)["f1"])

    sig = {
        "term_coverage": paired_bootstrap(d_cov),
        "halluc_per_answer": paired_bootstrap(d_hal),
        "rougeL_f1": paired_bootstrap(d_rouge),
        "note": "差值=核验后−核验前；CI不含0为显著。幻觉方向为负(降)才算好。",
    }
    out = json.load(open(OUT, encoding="utf-8"))
    out["sig"] = sig
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print("=== 方向3 配对 bootstrap（核验后 − 核验前，B=10000）===")
    for k in ["term_coverage", "halluc_per_answer", "rougeL_f1"]:
        v = sig[k]
        verdict = "显著" if v["significant"] else "不显著"
        print("%-18s 差%+.4f  95%%CI[%+.4f,%+.4f]  %s" %
              (k, v["obs"], v["ci95"][0], v["ci95"][1], verdict))


if __name__ == "__main__":
    main()
