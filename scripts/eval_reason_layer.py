# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/eval_reason_layer.py
# 作用：给「推理依据层」跑离线评测，不加载生成模型（除多轮实验外），只做确定性统计。
#   ① 句级溯源：358 条 R2+RAG 答案里，多少句能指回 top5 原文、多少句一句都指不回
#   ② 配伍禁忌：20 道反药题是否全部触发 + 358 道正常题是否误报
#   ③ 证候鉴别：20 例自建症状描述，gold 证型是否落在 top1 / top3
# 运行（在 Windows 终端敲）：
#   D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/eval_reason_layer.py
# 产物：outputs/reason_layer/证据_推理依据层_2026-12-13.json / .md
import json, os, sys, collections

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
from reason_layer import ReasonLayer, ConsultState

OUTDIR = os.path.join(BASE, "outputs", "reason_layer")
ANS = os.path.join(BASE, "outputs", "eval_v2", "gen_ft_rag.jsonl")

CONTRA_TEST = [
    ("甘草与甘遂同用会有什么后果？", ["F18-2"]),
    ("海藻和甘草可以一起入方吗？", ["F18-2"]),
    ("半夏和川乌同方使用需要注意什么？", ["F18-1"]),
    ("附子配贝母是否属于配伍禁忌？", ["F18-1"]),
    ("瓜蒌与草乌同用有问题吗？", ["F18-1"]),
    ("白及和附子能一起用吗？", ["F18-1"]),
    ("藜芦和人参可以同方吗？", ["F18-3"]),
    ("丹参和藜芦同用是否禁忌？", ["F18-3"]),
    ("细辛与藜芦同方有何风险？", ["F18-3"]),
    ("赤芍配藜芦属于哪类禁忌？", ["F18-3"]),
    ("硫黄和朴硝同用可以吗？", ["S19-1"]),
    ("水银与砒霜同用有何风险？", ["S19-2"]),
    ("狼毒和密陀僧能配伍吗？", ["S19-3"]),
    ("巴豆与牵牛子同用是否可行？", ["S19-4"]),
    ("丁香配郁金属于什么配伍关系？", ["S19-5"]),
    ("川乌与犀角同用是否相畏？", ["S19-6"]),
    ("牙硝和三棱可以一起用吗？", ["S19-7"]),
    ("官桂与赤石脂同方是否有问题？", ["S19-8"]),
    ("人参和五灵脂同用属于十九畏吗？", ["S19-9"]),
    ("甘遂、大戟、芫花与甘草同方叫什么禁忌？", ["F18-2"]),
]

# 自建 20 例：症状描述 → 期望证型（gold 取自证型表，避免自造标准）
DIFF_TEST = [
    ("咳嗽，痰白清稀，怕冷，没有发热，舌淡苔薄白，脉浮紧", ["风寒束肺证", "风寒犯肺证", "寒邪束表证"]),
    ("咳嗽，痰黄黏稠，嗓子疼，发热，舌尖红苔薄黄，脉浮数", ["风热犯肺证", "风热犯喉证"]),
    ("胃脘冷痛，得温则减，呕吐清水，舌淡苔白，脉沉迟", ["寒犯肠胃证", "寒犯肝胃证"]),
    ("胃脘胀痛，连及胸胁，嗳气频繁，舌苔薄白，脉弦", ["肝气犯胃证", "肝胃不和证", "肝郁气滞证"]),
    ("睡不着，心慌，健忘，脸色发白，舌淡，脉细弱", ["心血虚证", "心脾两虚证", "血虚证"]),
    ("心烦睡不着，口舌生疮，腰膝酸软，舌红无苔，脉细数", ["心肾不交证"]),
    ("头晕胀痛，面红目赤，急躁易怒，舌红苔黄，脉弦数", ["肝阳上亢证", "肝阳化风证"]),
    ("咽喉肿痛，吞咽困难，高热口渴，舌红苔黄厚，脉洪大而数", ["肺胃热盛犯喉证", "风热犯喉证"]),
    ("恶寒重，发热轻，无汗，头身疼痛，鼻塞流清涕，苔薄白，脉浮紧", ["风寒束表证", "寒邪束表证", "表寒证"]),
    ("发热，微恶风寒，咳嗽，口微渴，舌尖红，苔薄白，脉浮数", ["卫分证", "风热犯肺证"]),
    ("皮肤瘙痒，起风团，此起彼伏，遇风加重，舌淡苔薄白，脉浮", ["风客肌肤证", "瘾疹", "风瘙痒"]),
    ("关节疼痛，游走不定，屈伸不利，舌淡苔薄白，脉浮弦", ["风历关节证"]),
    ("肢体麻木，口眼歪斜，语言不利，舌苔薄白，脉浮数", ["风袭经络证", "邪阻经络证"]),
    ("吐血，便血，皮下瘀斑，面色白，神疲乏力，舌淡，脉细弱", ["气不摄血证"]),
    ("大汗淋漓，汗出如珠，四肢厥冷，脉微欲绝", ["亡阳证", "气脱证"]),
    ("午后潮热，颧红，口燥咽干，干咳少痰，舌红无苔，脉细数", ["肺阴虚证", "阴虚动风证"]),
    ("腹胀腹痛，嗳腐吞酸，不想吃饭，舌苔厚腻，脉滑", ["伤食证"]),
    ("鼻塞，流黄涕，鼻内灼热，前额胀痛，舌红苔微黄，脉浮数", ["风热犯肺鼻息不利证", "肺经郁热犯鼻证"]),
    ("眼睛红肿疼痛，畏光流泪，舌红苔黄，脉弦数", ["风热火毒攻目证", "水轮实热证", "风轮湿热证", "气轮湿热证", "肉轮风热证"]),
    ("耳鸣，听力减退，腰膝酸软，舌红少苔，脉细数", ["髓海不足伤耳证", "肾精不足证"]),
]


def load_answers():
    rows = [json.loads(l) for l in open(ANS, encoding="utf-8")]
    out = []
    for r in rows:
        picked = r.get("retrieved")
        if isinstance(picked, str):
            picked = json.loads(picked)
        out.append({"qid": r["qid"], "question": r["question"],
                    "answer": r["answer"], "picked": picked or []})
    return out


def part_trace(R, answers, thresh):
    tot = sup = 0
    per = []
    unsup_examples = []
    for a in answers:
        t = R.trace(a["answer"], a["picked"], thresh=thresh)
        s = t["stats"]
        tot += s["n_claim"]
        sup += s["n_supported"]
        per.append({"qid": a["qid"], "n_claim": s["n_claim"],
                    "n_supported": s["n_supported"],
                    "coverage": s["coverage"]})
        if len(unsup_examples) < 12:
            for u in t["unsupported"]:
                if len(unsup_examples) < 12:
                    unsup_examples.append({"qid": a["qid"], "sent": u})
    return {"thresh": thresh, "n_answers": len(answers),
            "n_claim": tot, "n_supported": sup,
            "coverage": round(sup / tot, 4) if tot else 0.0,
            "mean_coverage_per_answer": round(
                sum(p["coverage"] for p in per) / max(1, len(per)), 4),
            "unsupported_examples": unsup_examples, "per_answer": per}


def part_contra(R, answers):
    hit_rows = []
    ok = 0
    for q, want in CONTRA_TEST:
        hits = R.scan_contra(q)
        got = [h["id"] for h in hits]
        good = any(w in got for w in want)
        ok += good
        hit_rows.append({"question": q, "expect": want, "got": got, "ok": good})
    # 误报检查：正常题目/答案里出现反药对，多半是真该提示（如海藻玉壶汤）
    fp = []
    for a in answers:
        for h in R.scan_contra(a["question"]):
            fp.append({"qid": a["qid"], "where": "question", "id": h["id"], "a": h["a"], "b": h["b"]})
        for h in R.scan_contra(a["answer"]):
            fp.append({"qid": a["qid"], "where": "answer", "id": h["id"], "a": h["a"], "b": h["b"]})
    return {"n": len(CONTRA_TEST), "n_ok": ok,
            "acc": round(ok / len(CONTRA_TEST), 4),
            "detail": hit_rows, "hits_in_normal_set": fp}


def part_diff(R):
    rows = []
    top1 = top3 = 0
    for text, gold in DIFF_TEST:
        res = R.differentiate(text)
        names = [c["name"] for c in res["candidates"]]
        in1 = bool(names) and names[0] in gold
        in3 = any(n in gold for n in names[:3])
        top1 += in1
        top3 += in3
        rows.append({"text": text, "gold": gold, "got": names,
                     "top1": in1, "top3": in3,
                     "sufficient": res["sufficient"],
                     "deferred": [c["name"] for c in res["deferred"]]})
    return {"n": len(DIFF_TEST), "top1": top1, "top3": top3,
            "top1_acc": round(top1 / len(DIFF_TEST), 4),
            "top3_acc": round(top3 / len(DIFF_TEST), 4), "detail": rows}


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    R = ReasonLayer()
    answers = load_answers()
    print(f"答案 {len(answers)} 条；证型表 {len(R.entries)} 条；禁忌规则 {len(R.contra)} 组"
          f"（展开药对 {R.n_pairs()}）")

    trace = [part_trace(R, answers, t) for t in (0.20, 0.30, 0.40)]
    for t in trace:
        print(f"[溯源] 阈值 {t['thresh']}: 断言句 {t['n_claim']}，"
              f"有原文支撑 {t['n_supported']}，覆盖率 {t['coverage']:.4f}")

    contra = part_contra(R, answers)
    print(f"[禁忌] 触发 {contra['n_ok']}/{contra['n']} = {contra['acc']:.2%}；"
          f"正常题误报 {len(contra['hits_in_normal_set'])} 处")

    diff = part_diff(R)
    print(f"[鉴别] top1 {diff['top1_acc']:.2%}，top3 {diff['top3_acc']:.2%}")

    res = {"built_at": "2026-12-13",
           "syndrome_kb": {"n_entries": len(R.entries),
                           "n_with_tp": R.syn["n_with_tp"],
                           "n_with_diseases": R.syn["n_with_diseases"]},
           "contra": {"n_rules": len(R.contra), "n_pairs": R.n_pairs()},
           "trace": trace, "contra_eval": contra, "diff_eval": diff}
    p = os.path.join(OUTDIR, "证据_推理依据层_2026-12-13.json")
    json.dump(res, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", p)


if __name__ == "__main__":
    main()
