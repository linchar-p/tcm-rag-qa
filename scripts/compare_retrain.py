# -*- coding: utf-8 -*-
"""对比旧模型 vs 重训模型，逐指标标注方向（高好/低好）与变好/变坏/持平。

用法：
  python scripts/compare_retrain.py --old outputs/exp_ab_week/results.json \
      --new outputs/retrain_r1/eval/results_r1.json
"""
import argparse
import json
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 指标方向：(中文名, 方向 1=越高越好 -1=越低越好 0=分场景/中性, 单位)
DIRECTION = {
    "rougeL_f1":        ("ROUGE-L F1（答案与参考答案重合）", 1, ""),
    "bleu4":            ("BLEU-4（n-gram 精确率）", 1, ""),
    "term_coverage":    ("术语覆盖率（参考术语被写进答案）", 1, ""),
    "cov_ge50_rate":    ("覆盖率≥50%的题目占比", 1, ""),
    "halluc_per_answer":("幻觉词/答案（无依据领域术语数）", -1, "个"),
    "halluc_density":   ("幻觉密度（每千字答案的幻觉词，长度校正）", -1, "个/千字"),
    "answers_with_halluc":("含幻觉的答案占比", -1, ""),
    "truncated_ratio":  ("过短截断率（答案<参考长度25%）", -1, ""),
    "repetition4_ratio":("4-gram 重复率（复读程度）", -1, ""),
    "avg_len_chars":    ("平均答案长度", 0, "字"),
    "len_ratio_vs_ref": ("答案/参考长度比（越接近1越好）", 0, ""),
    "citation_rate":    ("出处标注率", 1, ""),
    "safety_marker_rate":("安全提示率", 1, ""),
    "refusal_rate":     ("拒答率（分场景，见说明）", 0, ""),
    "faithfulness_proxy":("忠实度代理（答案术语被上下文支撑比例）", 1, ""),
    "context_utilization":("上下文利用率（检索术语写进答案比例）", 1, ""),
    "mrr":              ("MRR（首个相关段落排名倒数）", 1, ""),
    "hit_at_3":         ("Hit@3", 1, ""),
    "term_recall_at_3": ("检索术语召回 Recall@3", 1, ""),
    "avg_sec_per_answer":("单题生成耗时", -1, "s"),
    "peak_gpu_gb":      ("显存峰值", -1, "GB"),
}

# 核心指标（判定"是否改善"的主依据）
CORE = ["rougeL_f1", "term_coverage", "halluc_per_answer", "truncated_ratio",
        "avg_len_chars", "citation_rate", "safety_marker_rate", "refusal_rate"]


def fmt(v, unit=""):
    if isinstance(v, float):
        s = f"{v:.4f}" if abs(v) < 1 else f"{v:.2f}"
    else:
        s = str(v)
    return s + unit


def judge(key, old, new):
    """返回 (变化标签, 变化量)。中性指标只报数值，不判好坏。"""
    d = new - old
    name, direction, unit = DIRECTION[key]
    if direction == 0:
        return "◐ 中性", d
    better = (d > 0) if direction == 1 else (d < 0)
    # 用相对容差判持平
    tol = max(abs(old) * 0.02, 0.005)
    if abs(d) <= tol:
        return "＝ 持平", d
    return ("✅ 变好" if better else "❌ 变坏"), d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", default="outputs/exp_ab_week/results.json")
    ap.add_argument("--new", default="outputs/retrain_r1/eval/results_r1.json")
    ap.add_argument("--arms", default="B0,A,B,AB")
    args = ap.parse_args()
    old = json.load(open(os.path.join(BASE, args.old), encoding="utf-8"))
    new = json.load(open(os.path.join(BASE, args.new), encoding="utf-8"))
    oa, na = old["arms"], new["arms"]

    # 派生指标：幻觉密度 = 幻觉词/答案 ÷ 平均长度 × 1000
    # 答案长度变化大时（重训后长度 3.5 倍），绝对幻觉数不可比，须按长度校正
    for arms in (oa, na):
        for arm, rec in arms.items():
            h, L = rec.get("halluc_per_answer"), rec.get("avg_len_chars")
            if isinstance(h, (int, float)) and isinstance(L, (int, float)) and L > 0:
                rec["halluc_density"] = h / L * 1000
            else:
                rec["halluc_density"] = 0.0

    print("=" * 90)
    print("重训前后逐指标对比（旧 merged 模型 → 新重训模型）")
    print("=" * 90)
    print("指标方向约定：✅越高越好 / ❌越低越好 / ◐分场景或中性")
    print()

    for arm in [a.strip() for a in args.arms.split(",") if a.strip()]:
        if arm not in oa or arm not in na:
            print(f"[跳过 {arm}：缺数据]"); continue
        print(f"\n########## ARM {arm} ##########")
        print(f"{'指标':<42} {'方向':<6} {'旧模型':>12} {'新模型':>12} {'变化':>12} {'判定':<10}")
        print("-" * 90)
        for key, (name, direction, unit) in DIRECTION.items():
            if key not in oa[arm] or key not in na[arm]:
                continue
            ov, nv = oa[arm][key], na[arm][key]
            if not isinstance(ov, (int, float)) or not isinstance(nv, (int, float)):
                continue
            tag, d = judge(key, ov, nv)
            dirn = "↑高好" if direction == 1 else ("↓低好" if direction == -1 else "◐中性")
            ds = f"{d:+.4f}" if abs(d) < 1 else f"{d:+.2f}"
            star = " ★" if key in CORE else ""
            print(f"{(name+star):<42} {dirn:<6} {fmt(ov,unit):>12} {fmt(nv,unit):>12} {ds:>12} {tag:<10}")

        # Win-Tie-Lose
        if "win_tie_lose" in na[arm]:
            w = na[arm]["win_tie_lose"]
            print(f"\n  逐题 Win/Tie/Lose（新模型 vs 自身 B0）："
                  f"{w['win']}/{w['tie']}/{w['lose']}  WinRate={w['win_rate']:.2%}")

    # 核心结论：B0 arm 新旧对比
    print("\n" + "=" * 90)
    print("判定：新 B0（重训模型，无 A 无 B 提示）相对旧 B0（塌缩基线）")
    print("=" * 90)
    if "B0" in oa and "B0" in na:
        improved = worse = flat = 0
        for key in CORE:
            if key not in oa["B0"] or key not in na["B0"]: continue
            tag, d = judge(key, oa["B0"][key], na["B0"][key])
            if tag.startswith("✅"): improved += 1
            elif tag.startswith("❌"): worse += 1
            else: flat += 1
        print(f"核心指标：变好 {improved} 项 / 变坏 {worse} 项 / 中性或持平 {flat} 项")


if __name__ == "__main__":
    main()
