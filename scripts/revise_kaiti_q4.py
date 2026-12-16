# -*- coding: utf-8 -*-
"""把开题报告第三章（四）「拟解决的主要问题及措施」对齐到三个具体问题。

原稿写的是技术侧老三条（知识来源分散、小模型微调收益不足、检索与生成耦合），
与选题背景和答辩 PPT P2/P6 的三个具体问题不一致。本版换成：
答案溯源 / 急症分级 / 禁忌核对，段末保留"事实交给检索、表达交给微调"的分工。

做法沿用 revise_kaiti_bg2.py：定位唯一标题锚点，单节点替换 XML 段落，
不触碰合并单元格结构。v3 原件不动，另存 v4。
"""
import zipfile, re, html, os
import xml.etree.ElementTree as ET

SRC = 'outputs/开题报告_选题背景重写_2026-12-14_v3.docx'
OUT = 'outputs/开题报告_问题措施对齐_2026-12-16_v4.docx'

PARAS = [
    '前面三个问题落到措施上，分别对应答案溯源、急症分级和禁忌核对。三项工作遵循同一条分工：事实依据交给检索，语言组织与问答格式交给微调。',
    '问题一：答案指不出原文，用户看不出结论从哪来。措施：建库时保留来源字段与块号；生成后把答案拆成句子，逐句在取回的 top5 片段里找二元组覆盖度最高的一块，标出块号和覆盖度，低于阈值就写“无原文支撑”，不硬凑依据。358 道题拆出 707 句需要依据的断言，435 句能指回 top5，占 61.5%，其余显式标出。',
    '问题二：急症分不清轻重，卒中主诉写了一整段药效却不说该就医。措施：按红旗征建立 14 条确定性分诊规则，其中 13 条急症征象、1 条常见轻症；命中即判 L1 立即急诊至 L4 居家，把等级与触发词放在答案开头，并写明当下该做什么。10 条急症主诉改后全部判为 L1 并提示拨打急救电话，10 条轻症全部判为居家、0 误报。',
    '问题三：禁忌依据被模型替换，结论可能对，理由却查不到。措施：从原文抽出 12 组反畏规则、展开 289 个药对，生成前扫描问句与答案中的药对，命中即提示并给出原文块号；对“相反相成”的经典方单列例外，不一律禁用。甘草配甘遂一例，原文写有“不宜与甘草同用”，改动后直接引用该块作为依据。',
    '这样安排也回应了技术侧的两个顾虑：微调只负责让 1.5B 模型学会中医药表达与问答格式，可训练参数规模可控；事实主要由检索提供，评估时把“检索未召回”和“召回后生成偏离”分开记录，便于定位瓶颈。',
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
head = [i for i, t in enumerate(texts) if t == '（四）拟解决的主要问题及措施']
tail = [i for i, t in enumerate(texts) if t == '四、课题研究进度安排']
assert len(head) == 1 and len(tail) == 1, f'锚点应各 1 个，实为 {len(head)}/{len(tail)}'
h, n = head[0], tail[0]
assert n == h + 5, f'原节结构异常：标题 {h}，下一节 {n}'
old = texts[h + 1:n]
assert len(old) == 4 and old[-1] == '', '原节应为 3 段正文 + 1 空段'
print('替换前该节正文', len(old) - 1, '段，共', sum(len(t) for t in old[:-1]), '字')

ppr = re.search(r'<w:pPr>.*?</w:pPr>', blocks[h + 1].group(0), re.S).group(0)
RUN_RPR = ('<w:rPr><w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体" w:cs="宋体"/>'
           '<w:kern w:val="0"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>')


def make_para(t):
    return ('<w:p>' + ppr + '<w:r>' + RUN_RPR
            + '<w:t xml:space="preserve">' + html.escape(t) + '</w:t></w:r></w:p>')


# 只替换 3 段正文，保留其后的空段与下一节标题
new_xml = (xml[:blocks[h + 1].start()]
           + ''.join(make_para(t) for t in PARAS)
           + xml[blocks[n - 1].start():])

ET.fromstring(new_xml)  # XML 可解析校验
nb = list(PARA_RE.finditer(new_xml))
nt = [text_of(m.group(0)).strip() for m in nb]
assert len(nb) == len(blocks) - 3 + len(PARAS), f'段落数 {len(nb)} 不符'
assert nt[h] == '（四）拟解决的主要问题及措施'
for k, t in enumerate(PARAS, 1):
    assert nt[h + k] == t, f'第 {k} 段校验失败'
assert nt[h + len(PARAS) + 2] == '四、课题研究进度安排', '进度安排位置错乱'
assert not any('知识来源分散、表述不一' in t for t in nt), '老三条残留'

blobs['word/document.xml'] = new_xml.encode('utf-8')
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for nm in names:
        z.writestr(nm, blobs[nm])

print('已生成', OUT)
print('新该节正文', len(PARAS), '段，共', sum(len(t) for t in PARAS), '字')
for t in PARAS:
    print('  -', len(t), '字 |', t[:26], '...')
