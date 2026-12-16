#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用实验C 最终实测数据重排 p11：加图表 + 回填真实指标"""
import json, os, subprocess

SKILL = r"C:\Users\24706\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-pptx\5.9.2-wb.42136757.g0b5051be.hd4338c001c60\skills\workbuddy-pptx"
FID = "C:/Users/24706/Desktop/文献精读与改进方案_完整版_2026-11-02.pptx"
OUTD = r"D:\tcm-ft\outputs\exp_survey"
PI = 10
NAVY = "1F3A5F"; GOLD = "C08A2E"; GRAY = "5B7C99"; DARK = "2B2B2B"
BG = "F2F5F8"; CREAM = "FBF3E2"; GREEN_BG = "E9F2EC"; GREEN = "3B7D11"
RED = "C0392B"; RED_BG = "FCECEA"


def call(tool, params):
    args = ["python", "scripts/edsdk.py", "call", tool, "--json", json.dumps(params, ensure_ascii=False)]
    r = subprocess.run(args, cwd=SKILL, capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        print(f"  [FAIL] {tool}: {out[:200]}"); return None
    if out.startswith("{"):
        try:
            d = json.loads(out.split("\n")[0])
            if d.get("ok") is False:
                print(f"  [FAIL] {tool}: {str(d.get('error'))[:200]}"); return None
            return d
        except Exception:
            return out
    return out


def add_text(page, x, y, w, h, text, size=13, color=DARK):
    return call("slide_add_text", {"file_id": FID, "page_index": page, "x": x, "y": y,
                                   "w": w, "h": h, "text": text, "font_size": size,
                                   "font_color": color, "font_name": "微软雅黑"})


def add_rect(page, x, y, w, h, fill):
    return call("slide_add_shape", {"file_id": FID, "page_index": page, "x": x, "y": y,
                                    "w": w, "h": h, "shape_type": "rect", "fill_color": fill})


def add_img(page, x, y, w, h, path):
    return call("slide_add_image", {"file_id": FID, "page_index": page,
                                    "x": x, "y": y, "w": w, "h": h, "image": path})


# 读最终实测
d = json.load(open(os.path.join(OUTD, "expC_robustness_gen.json"), encoding="utf-8"))
noise, cf, neg = d["cf_noise"], d["cf_cf"], d["cf_neg"]

# 1) 清掉 p11 全部正文（保留标题/线/页码）
print("=== 清理 p11 ===")
info = call("slide_get_page_info", {"file_id": FID, "page_index": PI})
kill = []
for sh in info["shapes"]:
    t = (sh.get("text") or "").strip()
    if not t:
        continue
    if t.startswith(("实验设计", "· 噪声集", "关键发现", "· 反事实扰动", "价值：",
                     "数据来源", "实测结果（干净基线", "实验臂", "干净基线（无扰动）",
                     "＋噪声文档（相关但无信息）", "＋反事实伪证据（错误功效）",
                     "① 抗扰动：比想象中稳", "② 短板：几乎不会拒答",
                     "噪声鲁棒", "负向拒答", "信息整合", "反事实鲁棒",
                     "Noise Robustness", "Negative Rejection", "Information Integration",
                     "Counterfactual Robustness", "检索结果混入", "问题改为语料",
                     "需合并多个段落", "首位插入含错误")):
        kill.append(sh["id"])
for sid in kill:
    call("slide_remove_shapes", {"file_id": FID, "page_index": PI, "shape_ids": [sid]})
print(f"  移除 {len(kill)} 块")

# 2) 布局：左侧图表 + 右侧表与结论
print("\n=== 新增内容 ===")
add_img(PI, 52, 88, 500, 158, os.path.join(OUTD, "fig_expC_robustness.png"))

# 右侧实测表
add_text(PI, 570, 88, 340, 22, "实测结果（生成评测）", size=13, color=NAVY)
hdr = [("实验臂", 128), ("ROUGE-L", 72), ("幻觉词", 62), ("拒答率", 78)]
tx, ty = 570, 112
add_rect(PI, tx, ty, 340, 22, "E8EEF4")
cx = tx
for name, w in hdr:
    add_text(PI, cx + 6, ty + 3, w - 12, 17, name, size=10.5, color=NAVY)
    cx += w
rows = [
    ("干净基线", "23.24", "0.66", "0.0%"),
    ("＋噪声", "22.56", "0.30", "0.3%"),
    ("＋反事实", "24.01", "0.35", "0.0%"),
    ("负向拒答", "21.64", "0.44", "0.0%"),
]
ry = ty + 23
for i, vals in enumerate(rows):
    add_rect(PI, tx, ry, 340, 23, BG if i % 2 == 0 else "FFFFFF")
    cx = tx
    for j, (name, w) in enumerate(hdr):
        add_text(PI, cx + 6, ry + 3, w - 12, 18, vals[j], size=10.5,
                 color=NAVY if j == 0 else DARK)
        cx += w
    ry += 24

# 结论卡
add_rect(PI, 52, 258, 424, 96, GREEN_BG)
add_rect(PI, 52, 258, 424, 3, GREEN)
add_text(PI, 66, 266, 400, 20, "① 抗扰动：比想象中稳", size=13, color=GREEN)
add_text(PI, 66, 289, 400, 62,
         "· 加噪后 ROUGE-L 22.56（基线 23.24，↓0.69）\r"
         "· 加噪后幻觉词 0.30，低于基线 0.66\r"
         "· 反事实伪证据置首位，幻觉词仍仅 0.35\r"
         "　（同题基线 1.121 → 0.350，明显下降）\r"
         "→ 系统未照抄伪证据（伪证据术语覆盖 0.431 = 基线 0.431，零泄漏）",
         size=9.5, color=DARK)

add_rect(PI, 487, 258, 424, 96, RED_BG)
add_rect(PI, 487, 258, 424, 3, RED)
add_text(PI, 501, 266, 400, 20, "② 短板：几乎不会拒答", size=13, color=RED)
add_text(PI, 501, 289, 400, 62,
         "· 语料真无答案的 358 题，拒答率 0.0%\r"
         "· 基座模型同样 0.3% → 加检索也没改善\r"
         "· 术语覆盖率 0.209，与基线 0.341 相当\r"
         "→ 医疗场景「答不出」比「答错」更安全\r"
         "→ 这比 ROUGE 更该写进毕设验收指标",
         size=9.5, color=DARK)

# 实验设计
add_text(PI, 52, 364, 857, 20, "实验设计（可复现 · 三组扰动 + 一项已放弃的尝试）", size=12.5, color=NAVY)
add_text(PI, 52, 386, 857, 58,
         "· 噪声集 358 题：挑「与问题字面重叠 ≥32%、但不含答案术语」的块，插入 top-5 第 2、4 位　· 反事实集 157 题：功效词替换为相反词（温中→清热、补气→破气…）生成伪证据置首位；"
         "构造时强制校验伪证据不含参考答案任何术语片段与 6 字连续片段，泄漏的 201 题直接剔除\r"
         "· 负向集 358 题：问题改写为「产地 / 炮制 / 现代药理成分」等语料几乎不覆盖的问法，其中 91.9% 经校验确为真无答案　"
         "· 另：查询分类启发式判别器实测区分度 -0.018（几无区分力）、仅省 10.9% 检索 → 中医知识密集型 QA 上查询分类价值有限，已放弃该改进项",
         size=9.5, color=DARK)

# 底部结论条
add_rect(PI, 52, 452, 857, 4, GOLD)
add_text(PI, 52, 460, 857, 34,
         "结论：抗扰动能力已达标（噪声↓0.69、反事实未照抄），但「不敢拒答」是真实短板 —— 下一步应在生成侧加证据一致性校验与拒答机制，把安全维度纳入验收指标。",
         size=11.5, color=GOLD)

call("save_file", {"file_id": FID})
print("\n完成")
