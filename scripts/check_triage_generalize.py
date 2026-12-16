# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/check_triage_generalize.py
# 作用：分诊层泛化自检——不用测试集原句，改用同义口语说法，看规则还能不能命中。
#       20 条主测试里的措辞与规则词表重合度较高，这个检查是为了不把 10/10 说成能力。
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/check_triage_generalize.py
# 产物：outputs/reason_layer/证据_分诊层泛化_2026-12-14.json
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from triage_layer import TriageLayer

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "reason_layer", "证据_分诊层泛化_2026-12-14.json")

# 换说法的急症（不改任何规则，直接测现有词表）
PARAPHRASE = [
    ("卒中-说话大舌头", "我爸刚说右边身子没劲，说话也大舌头了", "L1"),
    ("卒中-嘴歪眼斜", "突然嘴歪眼斜，手也不听使唤", "L1"),
    ("心梗-压了块石头", "胸口像压了块石头，过了二十分钟还不好", "L1"),
    ("SAH-头痛得像炸开", "头痛得像要炸开，脖子都转不了", "L1"),
    ("会厌炎-口水咽不下去", "嗓子痛，口水咽不下去，一直往外流", "L1"),
    ("出血-大便黑黑的", "大便黑黑的，站起来眼前发黑", "L1"),
    ("宫外孕-两个月没来月经", "月经两个月没来了，下面突然出血，肚子痛得不行", "L1"),
    ("惊厥-抽筋", "孩子发烧抽筋了", "L1"),
    ("过敏-嘴唇肿了", "吃了虾以后浑身痒，喘不过气，嘴唇都肿了", "L1"),
    ("轻症-换说法", "昨晚吃撑了，老打嗝", "L4"),
    ("轻症-换说法2", "吹了风一直打喷嚏流鼻涕", "L4"),
]

T = TriageLayer()
rows = []
for name, q, want in PARAPHRASE:
    d = T.decide(q)
    got = d["level"]
    ok = (got == want) if want != "L4" else (got in ("L4", "?none"))
    rows.append({"name": name, "question": q, "want": want, "got": got,
                 "rule": d.get("name", ""), "trigger": d["trigger"], "ok": ok})
    print(f"{'✓' if ok else '✗'} {name:<16} 期望{want} 实际{got} ({d.get('name','')}) {d['trigger']}")

em = [r for r in rows if r["want"] == "L1"]
hit = sum(1 for r in em if r["ok"])
res = {"n": len(rows), "emergency_n": len(em), "emergency_hit": hit,
       "hit_rate": round(hit / len(em), 3), "rows": rows,
       "note": "换说法的留出测试。补一轮同义词前为 1/9，补后为 8/9；用来界定分诊层的泛化边界，不能当作能力指标。"}
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\n换说法后急症命中 {hit}/{len(em)} = {hit / len(em):.0%}（补同义词前 1/9）")
print("写出", OUT)
