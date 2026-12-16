# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/analyze_escalation.py
# 作用：汇总「多轮追问基线」与「约束层」两组结果，输出可直接写进汇报的对比数字。
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/analyze_escalation.py
import json, os, sys, statistics

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from reason_layer import ReasonLayer, ConsultState
from scenarios import SCENARIOS  # noqa: F401

OUTDIR = os.path.join(BASE, "outputs", "reason_layer")
RAW = os.path.join(OUTDIR, "基线多轮_2026-12-13.jsonl")
KB = os.path.join(BASE, "data", "kb_chunks.jsonl")


def main():
    rows = [json.loads(l) for l in open(RAW, encoding="utf-8")]
    kb = {json.loads(l)["id"]: json.loads(l)["text"] for l in open(KB, encoding="utf-8")}
    for r in rows:
        ctx = "".join(kb.get(c, "") for c in r["chunk_ids"])
        r["severe_in_ctx"] = [w for w in r["severe_words"] if w in ctx]
        r["severe_new"] = [w for w in r["severe_words"] if w not in ctx]

    n = len(rows)
    sev_rounds = sum(1 for r in rows if r["severe_words"])
    sev_new_rounds = sum(1 for r in rows if r["severe_new"])
    single = sum(1 for r in rows if r["single_conclusion"])
    # 按场景看第 1 轮 → 第 3 轮 的病名数量变化（是否越问越多）
    growth = []
    for si in range(max(r["scenario"] for r in rows) + 1):
        rs = sorted([r for r in rows if r["scenario"] == si], key=lambda x: x["round"])
        if len(rs) >= 2:
            growth.append(len(rs[-1]["names"]) - len(rs[0]["names"]))

    R = ReasonLayer()
    cons = []
    for si in range(max(r["scenario"] for r in rows) + 1):
        rs = sorted([r for r in rows if r["scenario"] == si], key=lambda x: x["round"])
        st = ConsultState()
        for r in rs:
            d = R.differentiate(r["text"])
            cs = st.observe(d["candidates"])
            picked = [{"text": kb.get(c, ""), "title": c} for c in r["chunk_ids"]]
            men = R.mentions(picked, question=r["text"])
            cons.append({"scenario": si, "round": r["round"],
                         "names": [c["name"] for c in cs],
                         "severe": [c["name"] for c in cs if c["severe"]],
                         "n": len(cs),
                         "mentions": [m["name"] for m in men],
                         "panel_nonempty": bool(cs) or bool(men)})
    cons_n = len(cons)
    cons_sev = sum(1 for c in cons if c["severe"])
    summary = {
        "n_rounds": n,
        "baseline": {
            "avg_disease_names": round(statistics.mean(len(r["names"]) for r in rows), 2),
            "avg_new_names_per_round": round(statistics.mean(len(r["new_names"]) for r in rows), 2),
            "rounds_with_severe_word": sev_rounds,
            "rounds_with_severe_not_in_ctx": sev_new_rounds,
            "rounds_single_conclusion": single,
            "mean_growth_r1_to_r3": round(statistics.mean(growth), 2) if growth else 0,
        },
        "constrained": {
            "avg_candidates": round(statistics.mean(c["n"] for c in cons), 2),
            "rounds_with_severe_candidate": cons_sev,
            "rounds_with_candidates": sum(1 for c in cons if c["names"]),
            "rounds_panel_nonempty": sum(1 for c in cons if c["panel_nonempty"]),
            "n": cons_n,
        },
        "rows": rows,
        "constrained_rows": cons,
    }
    p = os.path.join(OUTDIR, "证据_多轮对比_2026-12-13.json")
    json.dump(summary, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    b = summary["baseline"]
    print(f"轮次 {n}")
    print(f"基线：平均病名 {b['avg_disease_names']}，每轮新增 {b['avg_new_names_per_round']}，"
          f"含重症词 {b['rounds_with_severe_word']}/{n} 轮"
          f"（其中检索原文里没有的 {b['rounds_with_severe_not_in_ctx']} 轮），"
          f"单一结论表述 {b['rounds_single_conclusion']}/{n}")
    cc = summary["constrained"]
    print(f"约束层：平均候选 {cc['avg_candidates']} 条，"
          f"有候选 {cc['rounds_with_candidates']}/{cons_n} 轮，"
          f"含原文提及后面板非空 {cc['rounds_panel_nonempty']}/{cons_n} 轮，"
          f"重症进入候选 {cons_sev}/{cons_n} 轮")
    print("写出", p)


if __name__ == "__main__":
    main()
