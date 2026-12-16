#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""修正 PPT 页码：新增 4 页后，原第 12-17 页页码需顺延为 12-17；
第 18-20 页（原 p14/p15/p16）补上页码 18/19/20。
"""
import json, subprocess, re

SKILL = r"C:\Users\24706\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-pptx\5.9.2-wb.42136757.g0b5051be.hd4338c001c60\skills\workbuddy-pptx"
FID = "C:/Users/24706/Desktop/文献精读与改进方案_完整版_2026-11-02.pptx"
GRAY = "5B7C99"


def call(tool, params):
    args = ["python", "scripts/edsdk.py", "call", tool, "--json", json.dumps(params, ensure_ascii=False)]
    r = subprocess.run(args, cwd=SKILL, capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        print(f"  [FAIL] {tool}: {out[:200]}")
        return None
    if out.startswith("{"):
        try:
            d = json.loads(out.split("\n")[0])
            if d.get("ok") is False:
                print(f"  [FAIL] {tool}: {str(d.get('error'))[:200]}")
                return None
        except Exception:
            pass
    return d if d else out


# 1) 改已有页码文本（p12~p17 的 8..13 → 12..17）
print("=== 顺延原页码 ===")
for pi in range(11, 17):        # 0-based 11..16 → 页 12..17
    info = call("slide_get_page_info", {"file_id": FID, "page_index": pi})
    if not info or not isinstance(info, dict):
        continue
    for sh in info["shapes"]:
        t = (sh.get("text") or "").strip()
        if sh.get("w") == 54 and sh.get("h") == 29 and t.isdigit():
            old = int(t)
            new = str(pi + 1)
            if old != new:
                call("slide_set_text", {"file_id": FID, "page_index": pi,
                                        "shape_id": sh["id"], "text": new})
                print(f"  p{pi+1}: 页码 {old} → {new}")

# 2) 给 p18/p19/p20 补页码（原第 14/15/16 页移位而来，缺页码）
print("\n=== 补充缺失页码 ===")
for pi in range(17, 20):        # 页 18/19/20
    info = call("slide_get_page_info", {"file_id": FID, "page_index": pi})
    if not info or not isinstance(info, dict):
        continue
    has = any((sh.get("w") == 54 and sh.get("h") == 29 and (sh.get("text") or "").strip().isdigit())
               for sh in info["shapes"])
    if has:
        print(f"  p{pi+1}: 已有页码，跳过")
        continue
    call("slide_add_text", {"file_id": FID, "page_index": pi, "x": 886, "y": 498,
                            "w": 54, "h": 29, "text": str(pi + 1),
                            "font_size": 12, "font_color": GRAY, "font_name": "微软雅黑"})
    print(f"  p{pi+1}: 已补页码 {pi+1}")

call("save_file", {"file_id": FID})
print("\n完成")
