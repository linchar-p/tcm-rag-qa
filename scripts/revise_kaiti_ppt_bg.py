# -*- coding: utf-8 -*-
"""按修订后的开题报告（一、选题背景三个具体问题）改进开题答辩 PPT。

改动范围：
  第 2 页  选题背景：由「领域需求 + 技术局限」两栏改为三个具体问题三栏，均带实测数字；
  第 4 页  研究目标：四条目标改为与三个问题一一对应，补一句基座规格；
  第 6 页  关键问题与措施：三条问题与选题背景、正文（四）对齐，措施写实际做法；
  第 5 页  技术路线：应用层补「依据」；
  第 10 页 后续安排：第一行补「依据面板」。

实现方式：按现有文本定位形状，改写 run 文本以保留字体；需要新增的列用 deepcopy 复制同类形状。
"""
import copy, os, shutil
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

SRC = r'C:/Users/24706/Desktop/开题答辩PPT.pptx'
BAK = 'outputs/开题答辩PPT_修改前备份_2026-12-14.pptx'
OUT = 'outputs/开题答辩PPT_2026-12-14.pptx'

os.makedirs('outputs', exist_ok=True)
shutil.copyfile(SRC, BAK)
prs = Presentation(SRC)

CARD_BG = RGBColor(0xF7, 0xF9, 0xFC)
LINE = RGBColor(0xD6, 0xDC, 0xE5)
BLUE = RGBColor(0x1E, 0x4F, 0xA8)


def find(slide, key, nth=0):
    hits = [s for s in slide.shapes if s.has_text_frame and key in s.text_frame.text]
    assert len(hits) > nth, f'未找到「{key}」（命中 {len(hits)}）'
    return hits[nth]


def set_lines(tf, lines):
    """保留首段格式，重写为 lines（每项一段）。"""
    ps = list(tf.paragraphs)
    tpl = copy.deepcopy(ps[0]._p)
    for p in ps:
        p._p.getparent().remove(p._p)
    for line in lines:
        new = copy.deepcopy(tpl)
        tf._txBody.append(new)
        para = tf.paragraphs[-1]
        runs = list(para.runs)
        assert runs, '模板段无 run'
        runs[0].text = line
        for r in runs[1:]:
            r._r.getparent().remove(r._r)


def clone_at(slide, shape, left, top, width=None, height=None):
    el = copy.deepcopy(shape._element)
    slide.shapes._spTree.append(el)
    new = slide.shapes[-1]
    new.left, new.top = Inches(left), Inches(top)
    if width is not None:
        new.width = Inches(width)
    if height is not None:
        new.height = Inches(height)
    return new


# ───────────────────────── 第 2 页：三个具体问题 ─────────────────────────
s2 = prs.slides[1]

# 蓝条标题
set_lines(find(s2, '核心问题：').text_frame,
          ['核心问题：答案答得出，但对不对、依据从哪来，提问的人看不出来'])

# 卡片：左卡改通栏，右卡删除
card = find(s2, '领域需求')
left_card = None
for sh in s2.shapes:
    if sh.name.startswith('矩形') and abs(sh.top.inches - 2.35) < 0.05 and sh.width.inches > 6:
        left_card = sh
assert left_card is not None
left_card.left, left_card.top = Inches(0.62), Inches(2.32)
left_card.width, left_card.height = Inches(12.08), Inches(3.18)
left_card.fill.solid()
left_card.fill.fore_color.rgb = CARD_BG
left_card.line.color.rgb = LINE
left_card.line.width = Pt(0.75)

right_card = None
for sh in s2.shapes:
    if sh.name.startswith('矩形') and abs(sh.left.inches - 8.15) < 0.05 and sh.height.inches > 3:
        right_card = sh
assert right_card is not None
right_card._element.getparent().remove(right_card._element)

# 基座小字删除（第 4 页另行补）
for sh in list(s2.shapes):
    if sh.has_text_frame and sh.text_frame.text.startswith('基座 Qwen2.5-1.5B-Instruct'):
        sh._element.getparent().remove(sh._element)

# 竖分隔线 ×2（复制顶部细线）
hline = None
for sh in s2.shapes:
    if sh.name.startswith('矩形') and sh.height.inches < 0.02:
        hline = sh
        break
assert hline is not None
for x in (4.52, 8.62):
    v = clone_at(s2, hline, x, 2.56, 0.012, 2.70)
    v.fill.solid()
    v.fill.fore_color.rgb = LINE
    v.line.fill.background()

COLS = [
    ('问题一 · 答案指不出原文', [
        '· 358 题拆出 707 句需依据的断言，仅 435 句（61.5%）能在 top5 原文里找到对应说法。',
        '· 问知母散里麻黄用量，答案写“知母苦寒降泄……”，原文没有这句。',
        '· 字面挑不出毛病，用户无从核对。',
    ]),
    ('问题二 · 追问就往重症走', [
        '· 10 组 × 3 轮共 30 轮，8 轮冒出原文没有的重症词：癌、恶性、衰竭、中风、危重。',
        '· 其中 6 轮整轮判断在原文里找不到依据。',
        '· 用户越补充，看到的结论越吓人。',
    ]),
    ('问题三 · 禁忌依据被替换', [
        '· 6.9 万块里含“十八反”“十九畏”字样的仅 17 条。',
        '· 甘草＋甘遂：top5 有“不宜与甘草同用”，答案没用，改引《神农本草经》两句，原文都查不到。',
        '· 结论可能对，理由却是补的。',
    ]),
]

title1 = find(s2, '领域需求')
body1 = find(s2, '中药、方剂、证候、症状')
title2 = find(s2, '技术局限')
body2 = find(s2, '对专业术语、方剂配伍')
titles = [title1, title2, clone_at(s2, title2, 8.82, 2.50, 3.50, 0.40)]
bodies = [body1, body2, clone_at(s2, body2, 8.82, 3.00, 3.50, 2.40)]

for i, (t, b) in enumerate(zip(titles, bodies)):
    x = (0.62, 4.72, 8.82)[i]
    t.left, t.top, t.width, t.height = Inches(x + 0.22), Inches(2.50), Inches(3.46), Inches(0.40)
    set_lines(t.text_frame, [COLS[i][0]])
    b.left, b.top, b.width, b.height = Inches(x + 0.22), Inches(3.02), Inches(3.46), Inches(2.40)
    set_lines(b.text_frame, COLS[i][1])

# 落点
set_lines(find(s2, '选题落点').text_frame,
          ['选题落点：三个问题换大模型也解决不了——事实交给检索、表达交给微调，答案要能指回原文。'])

# ───────────────────────── 第 4 页：目标对齐三个问题 ─────────────────────────
s4 = prs.slides[3]
set_lines(find(s4, '构建来源可追溯的知识库').text_frame,
          ['让答案可逐句指回原文：建库时保留来源与位置，生成后逐句标注出处与覆盖度。'])
set_lines(find(s4, '完成 Qwen2.5-1.5B-Instruct 的 LoRA').text_frame,
          ['让追问不再升级：把自述转成主症/次症/舌脉/反证，并列 2–4 个候选并说明缺什么。'])
set_lines(find(s4, '实现').text_frame,
          ['让禁忌依据取自原文：抽反畏规则表，生成前扫描药对并标出原文块号。'])
set_lines(find(s4, '交付 Web 问答原型').text_frame,
          ['完成系统集成与四组对照，量化微调与 RAG 各自的贡献。'])

# 右侧能力清单：第二条补「依据面板」
cap = find(s4, '自然语言提问')
set_lines(cap.text_frame, [
    '· 自然语言提问：中药功效、方剂组成、证候表现、治法原则。',
    '· 分点生成答案，附来源与依据面板。',
    '· 保留历史记录，便于连续查询与核对。',
    '· 本地部署，不依赖云端 API。',
])

# 四组对照上移，腾出底部放基座规格
four = find(s4, '四组对照：基座')
four.top, four.height = Inches(4.18), Inches(0.52)
for sh in s4.shapes:
    if sh.name.startswith('矩形') and sh.width.inches > 4 and sh.top.inches > 4.1:
        sh.top, sh.height = Inches(4.12), Inches(0.62)
        break

spec = clone_at(s4, four, 8.44, 4.86, 3.98, 0.78)
spec.text_frame.word_wrap = True
set_lines(spec.text_frame, [
    '基座 Qwen2.5-1.5B-Instruct：15.4 亿参数 / 28 层 / 隐藏维 1536；4bit 量化约 1GB，RTX 4060 8GB 可训可推。'
])
for p in spec.text_frame.paragraphs:
    for r in p.runs:
        r.font.size = Pt(10.5)

# ───────────────────────── 第 6 页：问题与措施 ─────────────────────────
s6 = prs.slides[5]
set_lines(find(s6, '知识分散').text_frame, ['答得通顺', '指不出原文'])
set_lines(find(s6, '统一知识表示').text_frame, ['句级溯源：每句话都标出处'])
set_lines(find(s6, '清洗去重、术语归一').text_frame, [
    '答案拆句后逐句在 top5 里找覆盖最高的一块，标出块号与覆盖度；低于阈值直接标“无原文支撑”。'
    '358 题实测 61.5% 可指回原文，其余显式标出，不假装有依据。'
])

set_lines(find(s6, '小模型事实').text_frame, ['越问越重', '只给单结论'])
set_lines(find(s6, '微调管表达，RAG 管事实').text_frame, ['结构化证据 + 重症准入门槛'])
set_lines(find(s6, '微调目标定位为术语敏感性').text_frame, [
    '把自述转成主症/次症/舌脉/反证逐条比对，始终并列 2–4 个候选并列出缺什么；'
    '重症类证型须两条以上主症且有舌脉才进候选，本轮无新证据时支持度不上涨。'
])

set_lines(find(s6, '检索与生成').text_frame, ['禁忌依据', '被模型替换'])
set_lines(find(s6, '分层评估').text_frame, ['规则表前置扫描，命中即给块号'])
set_lines(find(s6, '检索层与生成层指标分开记录').text_frame, [
    '从原文抽 12 组反畏规则、展开 289 个药对，生成前扫描问句与答案中的药对，命中即提示并给原文块号；'
    '对“相反相成”的经典方单列例外，不一律禁用。'
])

set_lines(find(s6, '判读口径').text_frame,
          ['三条措施用同一批题检验：溯源看覆盖率、鉴别看 top3、禁忌看命中与误报。'])

# ───────────────────────── 第 5 页 / 第 10 页 小改 ─────────────────────────
s5 = prs.slides[4]
set_lines(find(s5, 'Web 用户交互').text_frame,
          ['Web 用户交互', '提示组装与答案生成', '来源 · 依据 · 历史'])

s10 = prs.slides[9]
set_lines(find(s10, '完成系统设计与开发').text_frame,
          ['完成系统设计与开发：Web 问答、依据面板、历史记录；打通四组对照评测与日志留痕。'])

prs.save(OUT)
print('已生成', OUT)
print('页数', len(prs.slides))
