# -*- coding: utf-8 -*-
"""在黄丹版开题报告基础上：删掉硬件困难叙事，改为当前模型的具体规格。
约束：正文不加 [1] 类引用标记（保持叙述式）；参考文献表编号保留。
精确做法：单锚点、单节点替换，替换后立即 XML 解析校验。
"""
import zipfile, re, html, shutil, os
import xml.etree.ElementTree as ET

SRC = r'C:/Users/24706/Desktop/毕业设计/毕业设计（论文）开题报告黄丹2303280210.docx'
OUT = 'outputs/开题报告黄丹版_规格改写_2026-12-07.docx'

NEW_P043 = (
    '在模型选型上，本课题采用 Qwen2.5-1.5B-Instruct 作为基座模型。'
    '该模型为 Qwen2 架构的指令微调版本，参数规模约 15 亿，含 28 层 Transformer，'
    '隐藏维度 1536，前馈网络中间维度 8960，配置 12 个注意力头与 2 个键值头'
    '（分组查询注意力），词表规模 151936，最大上下文长度 32768，权重以 bfloat16 '
    '精度存储。这一规格兼顾中文理解与指令跟随能力，能够完成 LoRA 微调与量化推理。'
    '因此，本课题拟以该模型为基座，结合检索增强生成，构建一个知识来源可追溯的'
    '中医药知识问答系统。'
)

PARA_RE = re.compile(r'<w:p\b[^>]*>.*?</w:p>', re.S)
WT_RE = re.compile(r'(<w:t\b[^>]*>)(.*?)(</w:t>)', re.S)

with zipfile.ZipFile(SRC) as z:
    names = z.namelist()
    blobs = {n: z.read(n) for n in names}

xml = blobs['word/document.xml'].decode('utf-8')

# 定位唯一目标段落：同时含两个锚点
blocks = list(PARA_RE.finditer(xml))
hits = []
for m in blocks:
    t = ''.join(html.unescape(x) for x in re.findall(r'<w:t\b[^>]*>(.*?)</w:t>', m.group(0), re.S))
    if '在模型选型上' in t and '7B及以上' in t:
        hits.append(m)
assert len(hits) == 1, f'锚点命中 {len(hits)} 段，应为 1'
m = hits[0]
block = m.group(0)
tms = list(WT_RE.finditer(block))
assert len(tms) == 1, f'目标段 w:t 节点数 {len(tms)}，应为 1'
tm = tms[0]
new_block = block[:tm.start(2)] + html.escape(NEW_P043) + block[tm.end(2):]
new_xml = xml[:m.start()] + new_block + xml[m.end():]

# 校验：XML 可解析 + 单节点文本正确
ET.fromstring(new_xml)
check = ''.join(html.unescape(x) for x in re.findall(r'<w:t\b[^>]*>(.*?)</w:t>', new_block, re.S))
assert check == NEW_P043, '替换文本不一致'

blobs['word/document.xml'] = new_xml.encode('utf-8')

os.makedirs('outputs', exist_ok=True)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for n in names:
        z.writestr(n, blobs[n])
print('已生成', OUT)
print('新段落字数', len(NEW_P043))
