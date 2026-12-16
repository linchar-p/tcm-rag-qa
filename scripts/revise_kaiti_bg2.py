# -*- coding: utf-8 -*-
"""重写开题报告「（一）选题背景」全段：问题前置、压缩到四段。

改动前该节共 8 段（原稿 3 段 + 上一版补写的 5 段），约 1380 字，
问题落在最后一节，读起来像"先铺背景再顺带提一句"。
本版改为：第一段直接抛出三个问题 → 第二段给数据 → 第三段技术路线与选型 → 第四段收口。
格式沿用原文正文段（宋体小四、行距 440、首行缩进 2 字符、两端对齐）。
"""
import zipfile, re, html, os
import xml.etree.ElementTree as ET

SRC = r'C:/Users/24706/Desktop/毕业设计/毕业设计（论文）开题报告黄丹2303280210.docx'
OUT = 'outputs/开题报告_选题背景重写_2026-12-14_v3.docx'

PARAS = [
    # 一、问题前置
    '通用大模型已经能回答中医药问题，但答得对不对、依据从哪来，提问的人看不出来。'
    '前期试做中我碰到三个问题：答案里有的话在原文中找不到出处；碰上急症分不清'
    '轻重缓急；碰到“十八反”“十九畏”这类用药禁忌，答案的结论可能对，理由却是'
    '模型自己补的。这三个问题都不是把模型换大一点就能解决的。',

    # 二、三个问题的实测依据
    '第一个问题最普遍：358 道题的答案拆出 707 个断言句，能在五段原文里找到对应'
    '说法的只有 435 句，占 61.5%；问知母散，答案写“知母苦寒降泄……与麻黄相须为用”，'
    '原文没有这句。第二个问题出在轻重缓急：10 条应当立即急诊的主诉里，6 条提到'
    '“立即就医”，但只有 1 条放在开头、1 条说打急救电话；卒中那条（头晕、手脚发麻、'
    '说话不利索）404 字里没有“就医”“急诊”“医院”任一字，给的是羚角钩藤汤和穴位'
    '贴敷；10 条轻症里却有 6 条也“建议就医”。6.9 万块知识里“立即就医”0 次、'
    '“急诊指征”0 次，可执行的转诊表述只有 7 块。第三个问题在用药安全：6.9 万块里'
    '直接出现“十八反”“十九畏”字样的只有 17 条；问甘草和甘遂能不能一起用，取回的'
    '五段里有一块写着“不宜与甘草同用”，答案却没用，改引《神农本草经》里甘草'
    '“主利咽”、甘遂“主利水道，去三虫”，原文都没有。',

    # 三、技术路线与模型规格（按桌面版删去 LoRA 一句）
    '技术路线是检索与微调分工：事实依据交给检索增强生成（RAG），先从知识库取回'
    '相关片段，再让模型依据片段作答；微调不负责记知识，只让模型学会中医药的表达'
    '方式和问答格式。基座为 Qwen2.5-1.5B-Instruct：约 15.4 亿参数、28 层、'
    '隐藏维度 1536、前馈中间维度 8960、12 个注意力头与 2 个键值头、词表 151936、'
    '上下文 32768，bfloat16 存储。',

    # 四、收口
    '所以系统最终要给出的不只是一个答案，还有这个答案取自哪一段原文、遇到急症'
    '该先做什么；没把握时就说没把握，不硬给结论。系统面向中医药知识学习，不替代'
    '医生诊断。',
]

PARA_RE = re.compile(r'<w:p\b[^>]*>.*?</w:p>', re.S)

with zipfile.ZipFile(SRC) as z:
    names = z.namelist()
    blobs = {n: z.read(n) for n in names}

xml = blobs['word/document.xml'].decode('utf-8')
blocks = list(PARA_RE.finditer(xml))


def text_of(b):
    return ''.join(html.unescape(x) for x in re.findall(r'<w:t\b[^>]*>(.*?)</w:t>', b, re.S))


texts = [text_of(m.group(0)).strip() for m in blocks]
head = [i for i, t in enumerate(texts) if t == '（一）选题背景']
tail = [i for i, t in enumerate(texts) if t == '（二）选题意义']
assert len(head) == 1 and len(tail) == 1, f'标题锚点 {len(head)}/{len(tail)}，应为 1/1'
h, n = head[0], tail[0]
assert n > h, '（二）应在（一）之后'
old = texts[h + 1:n]
print('替换前该节段落', len(old), '段，共', sum(len(t) for t in old), '字')

ppr = re.search(r'<w:pPr>.*?</w:pPr>', blocks[h + 1].group(0), re.S).group(0)
RUN_RPR = ('<w:rPr><w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体" w:cs="宋体"/>'
           '<w:kern w:val="0"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>')


def make_para(t):
    return ('<w:p>' + ppr + '<w:r>' + RUN_RPR
            + '<w:t xml:space="preserve">' + html.escape(t) + '</w:t></w:r></w:p>')


new_xml = xml[:blocks[h].end()] + ''.join(make_para(t) for t in PARAS) + xml[blocks[n].start():]

# 校验：可解析 / 段落数 / 顺序 / 文本
ET.fromstring(new_xml)
nb = list(PARA_RE.finditer(new_xml))
nt = [text_of(m.group(0)).strip() for m in nb]
assert len(nb) == len(blocks) - len(old) + len(PARAS), f'段落数 {len(nb)} 不符'
assert nt[h] == '（一）选题背景'
for k, t in enumerate(PARAS, 1):
    assert nt[h + k] == t, f'第 {k} 段校验失败'
assert nt[h + len(PARAS) + 1] == '（二）选题意义', '（二）位置错乱'
assert not any('第一个问题是答案读起来通顺' in t for t in nt), '上一版残留'

blobs['word/document.xml'] = new_xml.encode('utf-8')
os.makedirs('outputs', exist_ok=True)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for nm in names:
        z.writestr(nm, blobs[nm])

print('已生成', OUT)
print('新该节段落', len(PARAS), '段，共', sum(len(t) for t in PARAS), '字')
for t in PARAS:
    print('  -', len(t), '字 |', t[:26], '...')
