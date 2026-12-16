# -*- coding: utf-8 -*-
"""在开题报告（黄丹版）的「（一）选题背景」末尾补写三个具体问题。

背景：导师指出选题背景只有大背景与技术路线，看不出这个题目到底想解决什么问题。
做法：在「模型选型」段之后、「（二）选题意义」之前插入 5 个正文段落，
      段落格式直接沿用原文正文段（宋体小四、行距 440、首行缩进 2 字符、两端对齐）。
约束：正文不加 [1] 类引用标记；数字均来自本项目实测，可指认到证据文件。
"""
import zipfile, re, html, os
import xml.etree.ElementTree as ET

SRC = r'C:/Users/24706/Desktop/毕业设计/毕业设计（论文）开题报告黄丹2303280210.docx'
OUT = 'outputs/开题报告_选题背景补三个问题_2026-12-13.docx'

PARAS = [
    '不过，做一个中医药问答系统本身已经不算新的题目。前期试做下来，我认为本课题真正'
    '要解决的是下面三个问题，它们都不是把模型换大一点就能绕过去的。',

    '第一个问题是答案读起来通顺，却指不出对应的原文。我拿 358 道题测过：把答案拆成句，'
    '只留涉及中药、方剂、证候这类需要依据的断言句，共 707 句，能在检索到的五段原文里'
    '找到对应说法的只有 435 句，占 61.5%。比如问“知母散”，答案里写“知母苦寒降泄，'
    '与麻黄相须为用”，检索回来的原文里根本没有这句话，是模型自己顺出来的。这类句子'
    '从字面上看不出毛病，用户也无从核对。',

    '第二个问题更隐蔽：症状补得越多，结论越往重里走。我按“先说不适、再补症状、'
    '又说加重”的路子设计了 10 组对话，每组追问 3 轮，共 30 轮，其中 8 轮的回答里出现了'
    '癌、肿瘤、恶性、器官衰竭、中风这类词，而这些词在当轮检索到的原文中一次都没有出现。'
    '升级不是资料推出来的，是模型自己在加码，用户越补充，看到的结论反而越吓人。',

    '第三个问题出在“十八反”“十九畏”这类硬性规则上，检索几乎帮不上忙。这类知识要么'
    '相反要么不相反，靠语义相近判断不了。近 6.9 万条知识块里，直接写着反畏关系的只有'
    '17 条，占不到万分之三；问“甘草和甘遂能不能一起用”，取回的五段原文一次也没碰到'
    '这 17 条。我实际问过，结论是对的，但理由是编的——《神农本草经》“甘草主利咽”、'
    '《伤寒论》“大黄甘遂汤”，这两句原文里都没有。最需要依据的地方，依据反而是凭空补的。',

    '所以本课题的重点不在把模型做大，而在让答案查得到出处、不因多问几句就升级、碰到'
    '用药禁忌时依据取自原文。这三件事落到技术实现上，分别是原文定位、追问约束和'
    '规则型知识处理三个环节。系统最终交付的也不只是“能答上来”，还包括'
    '“这句话是从哪一段来的”。',
]

PARA_RE = re.compile(r'<w:p\b[^>]*>.*?</w:p>', re.S)

with zipfile.ZipFile(SRC) as z:
    names = z.namelist()
    blobs = {n: z.read(n) for n in names}

xml = blobs['word/document.xml'].decode('utf-8')
blocks = list(PARA_RE.finditer(xml))


def text_of(b):
    return ''.join(html.unescape(x) for x in re.findall(r'<w:t\b[^>]*>(.*?)</w:t>', b, re.S))


# 定位锚点：模型选型段（唯一）
hits = [m for m in blocks if '在模型选型上' in text_of(m.group(0))]
assert len(hits) == 1, f'锚点命中 {len(hits)} 段，应为 1'
anchor = hits[0]

# 取该段的段落属性，新段落完全沿用
ppr = re.search(r'<w:pPr>.*?</w:pPr>', anchor.group(0), re.S).group(0)
RUN_RPR = ('<w:rPr><w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体" w:cs="宋体"/>'
           '<w:kern w:val="0"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr>')


def make_para(t):
    return ('<w:p>' + ppr
            + '<w:r>' + RUN_RPR + '<w:t xml:space="preserve">' + html.escape(t) + '</w:t></w:r>'
            + '</w:p>')


new_xml = xml[:anchor.end()] + ''.join(make_para(t) for t in PARAS) + xml[anchor.end():]

# 校验：XML 可解析、段落数增加 5、五段文本完整且位于锚点段之后
ET.fromstring(new_xml)
new_blocks = list(PARA_RE.finditer(new_xml))
assert len(new_blocks) == len(blocks) + len(PARAS), '段落数不符'
i = [k for k, m in enumerate(new_blocks) if '在模型选型上' in text_of(m.group(0))][0]
for k, t in enumerate(PARAS, 1):
    assert text_of(new_blocks[i + k].group(0)) == t, f'第 {k} 段校验失败'

blobs['word/document.xml'] = new_xml.encode('utf-8')
os.makedirs('outputs', exist_ok=True)
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for n in names:
        z.writestr(n, blobs[n])

print('已生成', OUT)
print('新增段落', len(PARAS), '段，合计', sum(len(t) for t in PARAS), '字')
for t in PARAS:
    print('  -', len(t), '字：', t[:24], '...')
