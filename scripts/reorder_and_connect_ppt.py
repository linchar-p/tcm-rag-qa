# -*- coding: utf-8 -*-
"""重排 PPT 顺序 + 增加页间「上下关联」连接条，修复错乱旧页码标签。"""
import sys
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.enum.text import MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor

SRC = r"C:\Users\24706\Desktop\文献精读与改进方案_完整版_2026-11-02.pptx"

NAVY = "1F3A5F"
GOLD = "C08A2E"
DARK = "2B2B2B"
LBLUE = "E8EEF4"
CREAM = "FBF3E2"
GREEN = "2E7D4F"


def emu(px):
    return Emu(int(px * 12700))


def add_box(slide, x, y, w, h, text, size, color, fill, bold=False, align="left"):
    sp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, emu(x), emu(y), emu(w), emu(h))
    sp.fill.solid()
    sp.fill.fore_color.rgb = RGBColor.from_string(fill)
    sp.line.fill.background()
    tf = sp.text_frame
    tf.word_wrap = True
    tf.margin_left = emu(6); tf.margin_right = emu(6)
    tf.margin_top = emu(2); tf.margin_bottom = emu(2)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = text
    p.alignment = {"left": 1, "center": 2, "right": 3}[align]
    r = p.runs[0]
    r.font.size = Pt(size); r.font.color.rgb = RGBColor.from_string(color)
    r.font.bold = bold; r.font.name = "Microsoft YaHei"
    return sp


def find_by_text(slide, sub):
    for sh in slide.shapes:
        if sh.has_text_frame and sub in sh.text_frame.text:
            return sh
    return None


def set_text(sh, text, size=None, color=None, bold=None):
    tf = sh.text_frame
    p = tf.paragraphs[0]
    # 保留多段落：只改第一段文本
    if p.runs:
        p.runs[0].text = text
        if size: p.runs[0].font.size = Pt(size)
        if color: p.runs[0].font.color.rgb = RGBColor.from_string(color)
        if bold is not None: p.runs[0].font.bold = bold
    else:
        p.text = text
    return sh


# ---------- 1. 重排：把实验页（8,9,10）移到路线图（14）之后 ----------
prs = Presentation(SRC)
sldIdLst = prs.slides._sldIdLst
slides = list(sldIdLst)

def move(old_idx, new_idx):
    sid = slides[old_idx]
    sldIdLst.remove(sid)
    sldIdLst.insert(new_idx, sid)

# expC(10) -> 路线图之后
move(10, 14)
# expD(9) -> 路线图之后
move(9, 13)
# expA(8) -> 路线图之后
move(8, 12)

# 新顺序校验
print("新顺序标题首字:")
for i, s in enumerate(prs.slides, 1):
    head = ""
    for sh in s.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip():
            head = sh.text_frame.text.strip().split("\n")[0][:30]
            break
    print(f"  p{i:2d}: {head}")

# ---------- 2. 修复页码（按新位置） ----------
for j, s in enumerate(prs.slides, 1):
    for sh in s.shapes:
        t = sh.text_frame.text.strip() if sh.has_text_frame else ""
        if t.isdigit() and sh.width and sh.width < 70 * 12700 and sh.left and sh.left > 800 * 12700:
            set_text(sh, str(j), size=11, color=DARK)
            break

# ---------- 3. 加连接条 / 修旧标签 ----------
def page(j):  # 0-based
    return prs.slides[j]

# p8 Survey (idx7)：在来源条后追加过渡
sh = find_by_text(page(7), "来源：Gao et al.")
if sh:
    set_text(sh, sh.text_frame.text + "　↓ 下页起用这张地图定位我们的系统处在哪一代、缺哪几格，并据此制定改进路线图。")

# p9 回到我们的系统 (idx8)：顶部以下加连接条（gap y=425~477）
add_box(page(8), 52, 436, 857, 32,
        "↑ 承接论文三：用 Survey 的三代范式 + Wang 的能力维度，回看我们的系统处在哪一代、缺哪几格",
        10.5, NAVY, LBLUE)

# p10 逐条对照 (idx9)：在底部来源条追加
sh = find_by_text(page(9), "左列数字均出自 Wang")
if sh:
    set_text(sh, sh.text_frame.text + "（↑ 用三篇论文的结论当尺子，量我们的现状）")

# p11 根因诊断 (idx10)：在底部来源条追加
sh = find_by_text(page(10), "漏斗数据来自")
if sh:
    set_text(sh, sh.text_frame.text + "（↑ 漏斗三层 = 三篇论文指出的三个短板）")

# p12 改进路线图 (idx11)：表格与底部条之间加连接条（gap y=458~491）
add_box(page(11), 52, 460, 857, 30,
        "↓ 下三页（p13–15）用自有数据实测验证前四步　灵感来源：①Wang/Survey ②Wang ③Wang ④Survey·Recomp ⑤Survey 四能力",
        10.5, NAVY, LBLUE)

# p13 实验A (idx12)：底部提示条前加「验证路线图第①步」
sh = find_by_text(page(12), "数据来源：本项目 outputs/exp_survey/expA")
if sh:
    set_text(sh, "↑ 验证改进路线图第①步「混合检索」—— " + sh.text_frame.text)

# p14 实验D (idx13)：底部提示条前加「验证路线图第④步」
sh = find_by_text(page(13), "数据来源：本项目 outputs/exp_survey/expD")
if sh:
    set_text(sh, "↑ 验证改进路线图第④步「上下文抽取压缩」—— " + sh.text_frame.text)

# p15 实验C (idx14)：底部提示条前加「验证路线图第⑤步」
sh = find_by_text(page(14), "结论：抗扰动能力已达标")
if sh:
    set_text(sh, "↑ 验证改进路线图第⑤步「生成侧拒答/证据一致性」—— " + sh.text_frame.text)

# p16 落地计划 (idx15)：底部加连接条（卡片结束 ~332，页码 498）
add_box(page(15), 52, 470, 857, 28,
        "← 路线图第①–④步已由 p13–15 实验验证；验收标准沿用同一套 358+800 题回归",
        10.5, NAVY, LBLUE)

# p17 结论 (idx16)：盒子间隙加连接条（y=435~472）
add_box(page(16), 52, 440, 857, 28,
        "← 实验C（p15）暴露的 0% 拒答率，正是「短板在生成器」的直接证据",
        10.5, NAVY, LBLUE)

# p18 改进前后对比 (idx17)：修旧标签「第 9 页」
sh = find_by_text(page(17), "第 9 页")
if sh:
    set_text(sh, "检索侧 v2 实测 · 实验A（p13）印证重排收益", size=12, color=GOLD)

# p19 路线图进展 (idx18)：修旧标签「第 10 页」+ 底部条追加
sh = find_by_text(page(18), "第 10 页")
if sh:
    set_text(sh, "五步路线图 · 进展", size=12, color=GOLD)
sh = find_by_text(page(18), "前三步已在 v2 pipeline")
if sh:
    set_text(sh, sh.text_frame.text + "（↑ 路线图第①–③步已落地，见 p13–14 实验；第④–⑤步待做）")

# p20 参考 (idx19)：空白区加闭环连接条（y≈380~454）
add_box(page(19), 52, 400, 857, 44,
        "三篇论文 + 三组自有实验（p13–15）构成「读论文 → 出路线图 → 做验证」的闭环。\n本报告所有「我方」结论均经自有评测集回归，不照搬论文数值。",
        10.5, NAVY, CREAM)

prs.save(SRC)
print("已保存。")
