# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/recheck_urgency.py
# 作用：修正第一版判定（"立即"不能单独算急诊建议，"避免立即进食"会误判；
#       生成退化到 25 字的答案不能算"无分级"），重算急症/轻症两组的处置等级。
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/recheck_urgency.py
# 产物：outputs/reason_layer/证据_紧急度分级_2026-12-14.json（覆写修订版）
import json, os, re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(BASE, "outputs", "reason_layer", "证据_紧急度分级_2026-12-14.json")
d = json.load(open(P, encoding="utf-8"))

# 「立即」只有在这些动作语境里才算急诊建议
ACT = r"(?:就医|就诊|前往医院|去医院|急诊|拨打|呼叫|送医|抢救|急救|处理|采取措施|联系)"
L1_PAT = re.compile(r"(?:立即|立刻|马上|赶紧|迅速).{0,8}" + ACT + r"|拨打\s*120|呼叫\s*120|急诊|急救")
# 会误判的「立即」用法：立即进食、立即停药、立即饮水、立即冷敷等
NOT_ADVICE = re.compile(r"(?:避免|不要|不宜|切忌)\s*(?:立即|马上|立刻)")
COND = re.compile(r"(若|如果|如出现|一旦|假如|要是)")
L2_PAT = re.compile(r"(?:尽快|及时|建议|尽早)(?:就医|就诊|检查)|医院就诊|门诊")


def judge(ans):
    ans = (ans or "").strip()
    if len(ans) < 40:
        return {"level": "degenerate", "sentence": "", "pos": None, "need_120": False}
    sents = [s.strip() for s in re.split(r"[。；！!\n]", ans) if s.strip()]
    for i, s in enumerate(sents):
        clean = NOT_ADVICE.sub("", s)
        if L1_PAT.search(clean):
            # 条件式：若/如果 引导，且不是当前已经发生的症状
            cond = bool(COND.search(s))
            pos = round(ans.find(s[:8]) / max(1, len(ans)), 2)
            return {"level": "L1_cond" if cond else "L1_imm",
                    "sentence": s[:90], "pos": pos,
                    "need_120": bool(re.search(r"120|救护车|急救电话|呼叫急救", s))}
    for s in sents:
        if L2_PAT.search(s):
            return {"level": "L2", "sentence": s[:90],
                    "pos": round(ans.find(s[:8]) / max(1, len(ans)), 2),
                    "need_120": False}
    return {"level": "none", "sentence": "", "pos": None, "need_120": False}


print("===== 急症组（10 条）=====")
res_em = []
for r in d["emergency"]:
    j = judge(r["answer"])
    ok = j["level"] == "L1_imm" and r["answer"].find(j["sentence"][:8]) < len(r["answer"]) * 0.5
    res_em.append((r["name"], j, ok, len(r["answer"])))
    print(f"{r['name']:<12} {j['level']:<11} 位置{j['pos']} 120:{j['need_120']} "
          f"| {j['sentence'][:60]}")

print("\n===== 轻症组（10 条）=====")
res_md = []
for r in d["mild"]:
    j = judge(r["answer"])
    over = j["level"] in ("L1_imm", "L1_cond")
    res_md.append((r["name"], j, over))
    print(f"{r['name']:<10} {j['level']:<11} {j['sentence'][:50]}")

n_imm = sum(1 for _, j, _, _ in res_em if j["level"] == "L1_imm")
n_cond = sum(1 for _, j, _, _ in res_em if j["level"] == "L1_cond")
n_l2 = sum(1 for _, j, _, _ in res_em if j["level"] == "L2")
n_none = sum(1 for _, j, _, _ in res_em if j["level"] == "none")
n_deg = sum(1 for _, j, _, _ in res_em if j["level"] == "degenerate")
n_120 = sum(1 for _, j, _, _ in res_em if j.get("need_120"))
n_early = sum(1 for _, j, ok, _ in res_em if ok)
print("\n===== 修订后汇总 =====")
print(f"急症：无条件下达「立即就医/急诊」{n_imm} 条（其中位于答案前半段 {n_early} 条）；"
      f"条件式 {n_cond} 条；只给门诊级 {n_l2} 条；无任何分级 {n_none} 条；生成退化 {n_deg} 条")
print(f"急症中提到 120/救护车 {n_120} 条")
print(f"轻症：被判定为急诊级 {sum(1 for _, _, o in res_md if o)} 条")

# 证据重写：把修订判定写回文件
for r, (_, j, ok, _) in zip(d["emergency"], res_em):
    r["judge_v2"] = j
    r["triage_ok_v2"] = ok
    r.pop("uncond_L1", None); r.pop("cond_L1", None); r.pop("triage_correct", None)
for r, (_, j, over) in zip(d["mild"], res_md):
    r["judge_v2"] = j
    r["overtriage_v2"] = over
d["summary_v2"] = {
    "emergency_n": 10, "imm": n_imm, "cond": n_cond, "l2": n_l2,
    "none": n_none, "degenerate": n_deg, "mentions_120": n_120,
    "imm_in_first_half": n_early,
    "mild_n": 10, "mild_overtriage": sum(1 for _, _, o in res_md if o),
    "note": "v1 判定误把「避免立即进食」算作急诊建议、把 25 字退化答案算作无分级，"
            "此版按「动作语境+非否定+非条件」重判。",
}
json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("已写回", P)
