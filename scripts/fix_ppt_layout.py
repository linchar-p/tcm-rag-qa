#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""修复新增页版式问题：
  1) p9 缺底部提示条（补上）
  2) p9/p10/p11 副标题宽 871 会与右侧「实测结论」标题重叠 → 收窄到 560
  3) p11 底部提示条 y=490 会与页码/脚注重叠 → 上移并压缩
"""
import json, subprocess

SKILL = r"C:\Users\24706\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-pptx\5.9.2-wb.42136757.g0b5051be.hd4338c001c60\skills\workbuddy-pptx"
FID = "C:/Users/24706/Desktop/文献精读与改进方案_完整版_2026-11-02.pptx"
GREEN_BG = "E9F2EC"
GREEN = "3B7D11"
GRAY = "5B7C99"


def call(tool, params):
    args = ["python", "scripts/edsdk.py", "call", tool, "--json", json.dumps(params, ensure_ascii=False)]
    r = subprocess.run(args, cwd=SKILL, capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        print(f"  [FAIL] {tool}: {out[:250]}")
        return None
    if out.startswith("{"):
        try:
            d = json.loads(out.split("\n")[0])
            if d.get("ok") is False:
                print(f"  [FAIL] {tool}: {str(d.get('error'))[:250]}")
                return None
            return d
        except Exception:
            return out
    return out


# ---------- 1) 收窄副标题（p9/p10/p11 = index 8/9/10） ----------
print("=== 收窄副标题 ===")
for pi in (8, 9, 10):
    info = call("slide_get_page_info", {"file_id": FID, "page_index": pi})
    if not isinstance(info, dict):
        continue
    for sh in info["shapes"]:
        t = (sh.get("text") or "").strip()
        if t.startswith("对应 Survey") and sh.get("w", 0) > 800:
            call("slide_set_shape_properties", {
                "file_id": FID, "page_index": pi, "shape_id": sh["id"],
                "w": 560})
            print(f"  p{pi+1}: 副标题宽 {sh['w']} → 560")

# ---------- 2) p9 补底部提示条 ----------
print("\n=== p9 补提示条 ===")
info = call("slide_get_page_info", {"file_id": FID, "page_index": 8})
has_bar = any((sh.get("fill") or "").upper() == GREEN_BG for sh in info["shapes"])
if not has_bar:
    call("slide_add_shape", {"file_id": FID, "page_index": 8, "x": 52, "y": 372,
                             "w": 857, "h": 66, "shape_type": "rect", "fill_color": GREEN_BG})
    call("slide_add_shape", {"file_id": FID, "page_index": 8, "x": 52, "y": 372,
                             "w": 4, "h": 66, "shape_type": "rect", "fill_color": GREEN})
    call("slide_add_text", {
        "file_id": FID, "page_index": 8, "x": 68, "y": 379, "w": 828, "h": 54,
        "text": "启示：Wang 的 α=0.3 是英文通用域的最优值，中医语料上不适用；且我们已用 RRF+重排（0.4561）超过线性加权最优，"
                "说明「先做重排」的优先级应高于「调融合权重」。",
        "font_size": 12, "font_color": GREEN, "font_name": "微软雅黑"})
    print("  已补")
else:
    print("  已存在，跳过")

# ---------- 3) p11 提示条上移，避免与页码重叠 ----------
print("\n=== p11 提示条位置修正 ===")
info = call("slide_get_page_info", {"file_id": FID, "page_index": 10})
for sh in info["shapes"]:
    t = (sh.get("text") or "").strip()
    fill = (sh.get("fill") or "").upper()
    y = sh.get("y", 0)
    if fill == GREEN_BG and y >= 480:
        call("slide_set_shape_properties", {"file_id": FID, "page_index": 10,
                                            "shape_id": sh["id"], "y": 452, "h": 42})
        print(f"  底条 {y} → 452")
    elif fill == GREEN and y >= 480:
        call("slide_set_shape_properties", {"file_id": FID, "page_index": 10,
                                            "shape_id": sh["id"], "y": 452, "h": 42})
        print(f"  竖条 {y} → 452")
    elif t.startswith("价值：") and y >= 480:
        call("slide_set_shape_properties", {"file_id": FID, "page_index": 10,
                                            "shape_id": sh["id"], "y": 456, "h": 36})
        print(f"  文本 {y} → 456")

call("save_file", {"file_id": FID})
print("\n完成")
