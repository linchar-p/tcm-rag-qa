# -*- coding: utf-8 -*-
"""修订上一轮 PPT 改造中的两处版式问题：
1) 第 2 页第二列正文出现「孤儿标点」（句号被挤到下一行），改短该句并收紧卡片高度；
2) 第 4 页误把底部「应用边界」色条当成四组对照的底板移动，导致横条穿页、四组对照文字被压住，恢复原位。
"""
import copy
from pptx import Presentation
from pptx.util import Inches

P = 'outputs/开题答辩PPT_2026-12-14.pptx'
prs = Presentation(P)


def find(slide, key, nth=0):
    hits = [s for s in slide.shapes if s.has_text_frame and key in s.text_frame.text]
    assert len(hits) > nth, f'未找到「{key}」'
    return hits[nth]


def set_lines(tf, lines):
    ps = list(tf.paragraphs)
    tpl = copy.deepcopy(ps[0]._p)
    for p in ps:
        p._p.getparent().remove(p._p)
    for line in lines:
        new = copy.deepcopy(tpl)
        tf._txBody.append(new)
        para = tf.paragraphs[-1]
        runs = list(para.runs)
        runs[0].text = line
        for r in runs[1:]:
            r._r.getparent().remove(r._r)


# ── 第 2 页 ──
s2 = prs.slides[1]
body2 = find(s2, '10 组 × 3 轮共 30 轮')
set_lines(body2.text_frame, [
    '· 10 组 × 3 轮共 30 轮，8 轮冒出原文没有的重症词：癌、恶性、衰竭、中风、危重。',
    '· 其中 6 轮整轮判断无原文依据。',
    '· 用户越补充，看到的结论越吓人。',
])

for sh in s2.shapes:
    if sh.name.startswith('矩形') and sh.width.inches > 11 and sh.height.inches > 2.5:
        sh.height = Inches(3.05)          # 收紧卡片下缘，与底部条间距更均衡
        break

# ── 第 4 页 ──
s4 = prs.slides[3]
# 底部「应用边界」色条回到原位
fixed = False
for sh in s4.shapes:
    if sh.name.startswith('矩形') and sh.width.inches > 11 and abs(sh.top.inches - 4.12) < 0.06:
        sh.top, sh.height = Inches(6.00), Inches(0.56)
        fixed = True
        break
assert fixed, '未找到被误移的底部色条'

# 四组对照文本框确认可见并微调位置
four = find(s4, '四组对照：基座')
four.left, four.top = Inches(8.44), Inches(4.16)
four.width, four.height = Inches(3.98), Inches(0.56)

prs.save(P)
print('版式修订完成')
for i in (2, 4):
    print(f'  第 {i} 页形状数', len(prs.slides[i - 1].shapes))
