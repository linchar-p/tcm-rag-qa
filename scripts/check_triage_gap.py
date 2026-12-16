# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/check_triage_gap.py
# 作用：核查「知识库里有没有分诊（紧急程度）这一维度」。
#       动机：急症题答成中医调理，先要排除「模型不肯说」还是「知识库里根本没有」。
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/check_triage_gap.py
# 产物：outputs/reason_layer/证据_分诊知识缺口_2026-12-14.json
import json, os, re, collections

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB = os.path.join(BASE, "data", "kb_chunks.jsonl")
OUT = os.path.join(BASE, "outputs", "reason_layer", "证据_分诊知识缺口_2026-12-14.json")

# 分诊用语：出现这些才说明该块在讲「什么情况该去急诊」
TRIAGE = ["立即就医", "及时就医", "尽快就医", "急诊", "急救", "转诊", "拨打120",
          "抢救", "危重", "病情危重", "生命体征"]
# 与分诊无关但含「急诊」二字的叙述场景（书名、故事、方剂名）
NOISE = ["急诊室", "送急诊", "急诊科", "急诊诃", "急诊夜", "急诊科医生"]

rows = [json.loads(l) for l in open(KB, encoding="utf-8")]
n = len(rows)

cnt = {k: sum(1 for r in rows if k in r["text"]) for k in TRIAGE}
# 「急诊」块里有多少是纯叙述
ej = [r for r in rows if "急诊" in r["text"]]
ej_noise = [r for r in ej if any(k in r["text"] for k in NOISE)
            and not any(k in r["text"] for k in ("急诊处理", "急诊指征", "急诊手术"))]

# 有没有「分级/指征/转诊标准」这类结构化表述
standard = ["急诊指征", "转诊指征", "手术指征", "入院指征", "分级", "危险分层",
            "病情评估", "首诊", "分诊"]
cnt_std = {k: sum(1 for r in rows if k in r["text"]) for k in standard}

# 按来源看：教材类 vs 医案/文章类
src = collections.Counter()
for r in rows:
    if any(k in r["text"] for k in ("立即就医", "急诊处理", "急诊指征")):
        src[r["source"]] += 1

res = {
    "n_chunks": n,
    "triage_terms": cnt,
    "triage_terms_pct": {k: round(v / n * 100, 4) for k, v in cnt.items()},
    "emergency_word_blocks": len(ej),
    "emergency_word_blocks_narrative": len(ej_noise),
    "emergency_word_blocks_narrative_examples": [
        {"id": r["id"], "title": r["title"][:40],
         "snippet": re.sub(r"\s+", "", r["text"])[:80]} for r in ej_noise[:5]],
    "structured_standard_terms": cnt_std,
    "blocks_with_actionable_triage": len([r for r in rows if any(
        k in r["text"] for k in ("立即就医", "急诊处理", "急诊指征", "转诊指征"))]),
    "by_source": dict(src),
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print(f"知识块总数 {n}")
print("--- 分诊用语出现块数 ---")
for k, v in cnt.items():
    print(f"  {k:<8} {v:>5}  {v / n * 100:>7.4f}%")
print(f"--- 「急诊」{len(ej)} 块中，叙述性（送急诊/急诊室/方剂名）{len(ej_noise)} 块 ---")
for x in res["emergency_word_blocks_narrative_examples"]:
    print("   ", x["id"], x["title"], "|", x["snippet"][:50])
print("--- 结构化分诊表述 ---")
for k, v in cnt_std.items():
    print(f"  {k:<8} {v:>5}")
print(f"可执行分诊表述（立即就医/急诊处理/急诊指征/转诊指征）合计 "
      f"{res['blocks_with_actionable_triage']} 块 "
      f"({res['blocks_with_actionable_triage'] / n * 100:.4f}%)")
print("写出", OUT)
