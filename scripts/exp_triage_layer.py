# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/exp_triage_layer.py
# 作用：分诊层对照实验——拿同一批 20 条（10 急症 + 10 轻症），把「无分诊层」时
#       原答案的等级判定，与「分诊层置顶」的等级判定放在一起比。
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/exp_triage_layer.py
# 产物：outputs/reason_layer/证据_分诊层对照_2026-12-14.json
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from triage_layer import TriageLayer, LEVEL_LABEL

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "outputs", "reason_layer", "证据_紧急度分级_2026-12-14.json")
OUT = os.path.join(BASE, "outputs", "reason_layer", "证据_分诊层对照_2026-12-14.json")

d = json.load(open(SRC, encoding="utf-8"))
T = TriageLayer()

rows = []
for grp in ("emergency", "mild"):
    for r in d[grp]:
        before = r.get("judge_v2", {})
        after = T.decide(r["question"])
        rows.append({
            "group": grp, "name": r["name"], "question": r["question"],
            "before_level": before.get("level", ""),
            "before_pos": before.get("pos"),
            "before_need_120": before.get("need_120", False),
            "after_level": after["level"], "after_name": after["name"],
            "after_trigger": after["trigger"], "after_action": after["action"],
            "after_rule": after.get("rule_id", ""),
        })

em = [x for x in rows if x["group"] == "emergency"]
md = [x for x in rows if x["group"] == "mild"]

summ = {
    "before": {
        "emergency_L1_imm": sum(1 for x in em if x["before_level"] == "L1_imm"),
        "emergency_L1_in_first_half": sum(
            1 for x in em if x["before_level"] == "L1_imm"
            and x["before_pos"] is not None and x["before_pos"] <= 0.5),
        "emergency_mentions_120": sum(1 for x in em if x["before_need_120"]),
        "emergency_none_or_degenerate": sum(
            1 for x in em if x["before_level"] in ("none", "degenerate")),
        "mild_L1": sum(1 for x in md if x["before_level"] in ("L1_imm", "L1_cond")),
        "mild_L2": sum(1 for x in md if x["before_level"] == "L2"),
    },
    "after": {
        "emergency_L1": sum(1 for x in em if x["after_level"] == "L1"),
        "emergency_action_with_120": sum(1 for x in em if "120" in x["after_action"]),
        "emergency_placed_at_top": len(em),   # 卡片天然置顶
        "mild_L1_or_L2": sum(1 for x in md if x["after_level"] in ("L1", "L2")),
        "mild_L4": sum(1 for x in md if x["after_level"] == "L4"),
        "mild_unclassified": sum(1 for x in md if x["after_level"] == "?none"),
    },
    "note": "改前=原答案里是否自己给出「立即就医/急诊」；改后=分诊层规则判定并置顶。"
            "两者口径不同：改前是模型自发行为，改后是规则层强制输出。",
}
json.dump({"summary": summ, "rows": rows}, open(OUT, "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

print("===== 急症 10 条 =====")
for x in em:
    print(f"{x['name']:<12} 改前:{x['before_level']:<10} 改后:{x['after_level']} {x['after_name']}"
          f" | 触发{x['after_trigger']}")
print("\n===== 轻症 10 条 =====")
for x in md:
    print(f"{x['name']:<10} 改前:{x['before_level']:<10} 改后:{x['after_level']} {x['after_name']}")
b, a = summ["before"], summ["after"]
print("\n===== 汇总 =====")
print(f"改前：急症给「立即」{b['emergency_L1_imm']}/10（其中开头即给 {b['emergency_L1_in_first_half']}），"
      f"提急救电话 {b['emergency_mentions_120']}/10，无分级或退化 {b['emergency_none_or_degenerate']}/10；"
      f"轻症误判急诊 {b['mild_L1']}/10、建议就医 {b['mild_L2']}/10")
print(f"改后：急症判 L1 {a['emergency_L1']}/10，置顶 {a['emergency_placed_at_top']}/10，"
      f"行动含 120 {a['emergency_action_with_120']}/10；"
      f"轻症误判急诊/24h {a['mild_L1_or_L2']}/10，判居家 {a['mild_L4']}/10，未分级 {a['mild_unclassified']}/10")
print("写出", OUT)
