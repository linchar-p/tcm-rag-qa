# -*- coding: utf-8 -*-
"""
对比报告生成：读取 answers_base.jsonl 与 answers_ft.jsonl，
做自动指标(平均长度、参考答案关键词覆盖率、响应速度)并生成 outputs/comparison.md。
人工评分(准确性/完整性/幻觉)留空由汇报人填写。
"""
import json
import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT = os.path.join(BASE, "outputs")


def load(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def keywords(text):
    # 抽取中文名词性片段(2~4字连续汉字)作为关键词，用于覆盖率估计
    return set(re.findall(r"[一-龥]{2,4}", text or ""))


def coverage(answer, reference):
    ref_kw = keywords(reference)
    if not ref_kw:
        return 0.0
    ans_kw = keywords(answer)
    hit = len(ref_kw & ans_kw)
    return round(hit / len(ref_kw), 3)


def summarize(rows):
    n = len(rows)
    avg_len = round(sum(len(r["answer"]) for r in rows) / n, 1) if n else 0
    avg_cov = round(sum(coverage(r["answer"], r["reference"]) for r in rows) / n, 3) if n else 0
    avg_tps = round(sum(r["tokens_per_sec"] for r in rows) / n, 2) if n else 0
    return n, avg_len, avg_cov, avg_tps


def main():
    base = load(os.path.join(OUTPUT, "answers_base.jsonl"))
    ft = load(os.path.join(OUTPUT, "answers_ft.jsonl"))
    bmap = {r["id"]: r for r in base}
    fmap = {r["id"]: r for r in ft}

    nb, al_b, cov_b, tps_b = summarize(base)
    nf, al_f, cov_f, tps_f = summarize(ft)

    lines = []
    lines.append("# 微调前后对比测试报告\n")
    lines.append("> 自动生成，人工准确性/完整性/幻觉评分请汇报人补充。\n")
    lines.append("## 一、总体指标\n")
    lines.append("| 指标 | 微调前(基座) | 微调后 | 变化 |")
    lines.append("|---|---|---|---|")
    lines.append(f"| 样本数 | {nb} | {nf} | - |")
    lines.append(f"| 平均回答长度(字) | {al_b} | {al_f} | {al_f-al_b:+.1f} |")
    lines.append(f"| 参考答案关键词覆盖率 | {cov_b} | {cov_f} | {cov_f-cov_b:+.3f} |")
    lines.append(f"| 平均响应速度(token/s) | {tps_b} | {tps_f} | {tps_f-tps_b:+.2f} |")
    lines.append("")
    lines.append("## 二、逐题对比\n")
    lines.append("| # | 问题 | 微调前覆盖 | 微调后覆盖 | 人工评分(前/后) |")
    lines.append("|---|---|---|---|---|")
    for qid in sorted(set(bmap) | set(fmap)):
        b = bmap.get(qid, {})
        f = fmap.get(qid, {})
        cov_b_s = coverage(b.get("answer", ""), b.get("reference", "")) if b else "-"
        cov_f_s = coverage(f.get("answer", ""), f.get("reference", "")) if f else "-"
        lines.append(f"| {qid} | {(b or f).get('question','')[:30]} | {cov_b_s} | {cov_f_s} | / |")

    lines.append("\n## 三、典型样例(回答全文)\n")
    for qid in sorted(set(bmap) & set(fmap)):
        b = bmap[qid]
        f = fmap[qid]
        lines.append(f"### Q{qid}. {b['question']}\n")
        lines.append(f"**参考答案**：{b['reference']}\n")
        lines.append(f"**微调前**：{b['answer']}\n")
        lines.append(f"**微调后**：{f['answer']}\n")

    out = os.path.join(OUTPUT, "comparison.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("saved ->", out)
    print(f"base: len={al_b} cov={cov_b} tps={tps_b}")
    print(f"ft  : len={al_f} cov={cov_f} tps={tps_f}")


if __name__ == "__main__":
    main()
