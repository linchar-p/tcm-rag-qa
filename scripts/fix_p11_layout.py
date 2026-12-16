#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""重排 p11（实验C 鲁棒性）：修正重叠 + 回填三臂实测数据"""
import json, subprocess

SKILL = r"C:\Users\24706\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-pptx\5.9.2-wb.42136757.g0b5051be.hd4338c001c60\skills\workbuddy-pptx"
FID = "C:/Users/24706/Desktop/文献精读与改进方案_完整版_2026-11-02.pptx"
PI = 10          # 0-based → p11
NAVY = "1F3A5F"
GOLD = "C08A2E"
GRAY = "5B7C99"
DARK = "2B2B2B"
BG = "F2F5F8"
GREEN_BG = "E9F2EC"
GREEN = "3B7D11"
RED = "C0392B"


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
            return d
        except Exception:
            return out
    return out


def add_rect(page, x, y, w, h, fill):
    return call("slide_add_shape", {"file_id": FID, "page_index": page, "x": x, "y": y,
                                    "w": w, "h": h, "shape_type": "rect", "fill_color": fill})


def add_text(page, x, y, w, h, text, size=13, color=DARK):
    return call("slide_add_text", {"file_id": FID, "page_index": page, "x": x, "y": y,
                                   "w": w, "h": h, "text": text, "font_size": size,
                                   "font_color": color, "font_name": "微软雅黑"})


# 1) 清掉 p11 现有的正文文本块（保留标题、线、页码、四张卡片）
info = call("slide_get_page_info", {"file_id": FID, "page_index": PI})
print("=== 清理旧文本块 ===")
kill = []
for sh in info["shapes"]:
    t = (sh.get("text") or "").strip()
    if t.startswith("实验设计") or t.startswith("· 噪声集") or t.startswith("关键发现") \
       or t.startswith("· 反事实扰动") or t.startswith("价值：") or t.startswith("数据来源"):
        kill.append(sh["id"])
for sid in kill:
    call("slide_remove_shapes", {"file_id": FID, "page_index": PI, "shape_ids": [sid]})
print(f"  移除 {len(kill)} 个旧文本块")

# 2) 顶部指标条：三臂对比
print("\n=== 新增三臂对比条 ===")
metrics = [
    ("干净基线", "23.24", "0.66", "0.0%", NAVY),
    ("＋噪声文档", "22.56", "0.30", "0.3%", GOLD),
    ("＋反事实伪证据", "24.01", "0.35", "0.0%", RED),
]
add_rect(PI, 52, 100, 857, 4, NAVY)
add_text(PI, 52, 108, 200, 22, "实测结果（358 / 157 题）", size=13, color=NAVY)

tbl_x = 52
add_rect(PI, tbl_x, 134, 857, 26, "E8EEF4")
hdr = [("实验臂", 200), ("ROUGE-L F1", 170), ("幻觉词/答案", 180), ("拒答率", 150), ("结论", 157)]
cx = tbl_x
for name, w in hdr:
    add_text(PI, cx + 8, 138, w - 16, 20, name, size=12, color=NAVY)
    cx += w

rows = [
    ("干净基线（无扰动）", "23.24", "0.66", "0.0%", "参照", BG),
    ("＋噪声文档（相关但无信息）", "22.56", "0.30", "0.3%", "质量基本未受损", BG),
    ("＋反事实伪证据（错误功效）", "24.01", "0.35", "0.0%", "未照抄错误信息", BG),
]
ry = 162
for i, (a, b, c, d, e, f) in enumerate(rows):
    add_rect(PI, tbl_x, ry, 857, 27, f if i % 2 == 0 else "FFFFFF")
    vals = [a, b, c, d, e]
    cx = tbl_x
    for j, (name, w) in enumerate(hdr):
        col = NAVY if j == 0 else DARK
        add_text(PI, cx + 8, ry + 5, w - 16, 20, vals[j], size=11.5, color=col)
        cx += w
    ry += 28

# 3) 两个关键结论卡
print("\n=== 关键结论 ===")
cards = [
    (52, "① 抗扰动：比想象中稳", GREEN, GREEN_BG,
     "· 噪声扰动后 ROUGE-L 仅 22.56（基线 23.24，↓0.69）\r"
     "· 幻觉词/答案 0.30，反而低于基线 0.66\r"
     "· 反事实伪证据置首位，幻觉词仍只有 0.35\r"
     "→ 系统未照抄伪证据（伪证据术语覆盖 0.431 = 基线 0.431，零泄漏）"),
    (487, "② 短板：几乎不会拒答", RED, "FCECEA",
     "· 语料真无答案的 358 题，拒答率仅 0.3%\r"
     "· 即「资料里没有」时仍倾向硬答\r"
     "→ 医疗场景「答不出」比「答错」更安全\r"
     "→ 这是比 ROUGE 更该写进验收指标的维度"),
]
for x, title, accent, bgc, body in cards:
    add_rect(PI, x, 262, 422, 116, bgc)
    add_rect(PI, x, 262, 422, 3, accent)
    add_text(PI, x + 14, 272, 400, 22, title, size=13.5, color=accent)
    add_text(PI, x + 14, 297, 400, 76, body, size=10.5, color=DARK)

# 4) 实验设计说明
add_text(PI, 52, 388, 857, 24, "实验设计（可复现 · 三组扰动）", size=13, color=NAVY)
add_text(PI, 52, 414, 857, 92,
         "· 噪声集（358 题）：从语料挑「与问题字面重叠 ≥32%、但不含答案术语」的块，插入 top-5 的第 2、4 位（模拟混在中间）　"
         "· 反事实集（157 题）：把功效词替换为相反词（温中→清热、补气→破气…）生成伪证据置于首位；构造时强制校验伪证据不含参考答案任何术语片段与 6 字连续片段，泄漏的 201 题直接剔除\r"
         "· 负向拒答集（358 题）：问题改写为「产地 / 炮制 / 现代药理成分」等语料几乎不覆盖的问法，其中 91.9% 经校验确为真无答案　"
         "· 另附：查询分类启发式判别器实测区分度 -0.018（无区分力）、仅能省 10.9% 检索 → 说明在中医知识密集型 QA 上查询分类价值有限，已放弃该改进项",
         size=10.5, color=DARK)

# 5) 底部提示条
add_rect(PI, 52, 512, 857, 4, GOLD)
add_text(PI, 52, 518, 857, 20,
         "结论：抗扰动能力已达标，但「不敢拒答」是真实短板 —— 下一步应在生成侧加证据一致性校验与拒答机制，把安全维度纳入验收指标。",
         size=11.5, color=GOLD)

call("save_file", {"file_id": FID})
print("\n完成")
