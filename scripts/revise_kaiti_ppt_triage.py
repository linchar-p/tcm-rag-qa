# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/revise_kaiti_ppt_triage.py
# 作用：开题答辩 PPT 按「分诊层」新结论同步修改（问题二由「追问升级」改为「急症分级失准」）。
# 运行：D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/revise_kaiti_ppt_triage.py
# 产物：outputs/开题答辩PPT_2026-12-14_分诊版.pptx（并回写桌面）
import shutil, os
from pptx import Presentation

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESK = r"C:/Users/24706/Desktop/开题答辩PPT.pptx"
BAK = os.path.join(BASE, "outputs", "开题答辩PPT_修改前备份_2026-12-14b.pptx")
OUT = os.path.join(BASE, "outputs", "开题答辩PPT_2026-12-14_分诊版.pptx")

if not os.path.exists(BAK):
    shutil.copyfile(DESK, BAK)
shutil.copyfile(BAK, OUT)
prs = Presentation(OUT)


def find(slide, needle):
    hits = [sh for sh in slide.shapes if sh.has_text_frame and needle in sh.text_frame.text]
    assert len(hits) == 1, f"「{needle}」命中 {len(hits)} 个"
    return hits[0]


def set_para(p, text):
    runs = p.runs
    runs[0].text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


# ---------- 第 2 页：问题二整栏 ----------
s2 = prs.slides[1]
set_para(find(s2, "问题二 · 追问就往重症走").text_frame.paragraphs[0], "问题二 · 急症分不清轻重")
body = find(s2, "10 组 × 3 轮共 30 轮")
new_lines = [
    "· 10 条急症主诉，6 条提“立即就医”，仅 1 条放开头、1 条提急救电话。",
    "· 卒中那条 404 字无“就医”“急诊”，只给羚角钩藤汤。",
    "· 6.9 万块知识里“立即就医”0 次，转诊表述 7 块。",
]
paras = body.text_frame.paragraphs
assert len(paras) == len(new_lines), len(paras)
for p, t in zip(paras, new_lines):
    set_para(p, t)

# 底部落点
set_para(find(s2, "选题落点：").text_frame.paragraphs[0],
         "选题落点：三个问题换大模型也解决不了——事实交给检索、表达交给微调，答案要能指回原文、急症先分级。")

# ---------- 第 4 页：目标 02 ----------
s4 = prs.slides[3]
set_para(find(s4, "让追问不再升级").text_frame.paragraphs[0],
         "让急症先分级：按红旗征规则判定紧急等级并置顶，重症不下结论但必须给排查建议。")

# ---------- 第 6 页：问题 02 与措施 ----------
s6 = prs.slides[5]
tag = find(s6, "越问越重")
repl = {"越问越重": "急症分不清", "只给单结论": "轻重缓急"}
for p in tag.text_frame.paragraphs:
    t = p.text.strip()
    if t in repl:
        set_para(p, repl[t])
set_para(find(s6, "结构化证据 + 重症准入门槛").text_frame.paragraphs[0],
         "红旗征分诊层：等级置顶，触发词可查")
set_para(find(s6, "把自述转成主症/次症/舌脉/反证").text_frame.paragraphs[0],
         "按临床分诊共识建 14 条分诊规则，命中即判 L1 立即急诊 / L2 24 小时 / L3 门诊 / L4 居家，卡片置顶并标出触发词与当前该做什么；急症 10/10 判 L1，轻症 10/10 判居家、0 误报。")
set_para(find(s6, "效果：溯源 61.5%").text_frame.paragraphs[0],
         "效果：溯源 61.5% 可指回原文｜分诊急症 10/10 判 L1、轻症 0 误报｜禁忌 20/20 命中，358 题触发 3 处。")

prs.save(OUT)
print("已生成", OUT)

# 回写桌面
try:
    shutil.copyfile(OUT, DESK)
    print("已覆盖桌面")
except Exception as e:
    print("覆盖桌面失败（可能被占用）：", e)
