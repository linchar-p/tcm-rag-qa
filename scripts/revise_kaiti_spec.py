# -*- coding: utf-8 -*-
"""开题报告：删除硬件困难表述，改为写当前基座模型具体规格。
用法：venv/Scripts/python.exe scripts/revise_kaiti_spec.py
按段落整段替换，每个段落只改一次，避免区间重叠破坏 XML。
"""
import re, zipfile, shutil, os

SRC = r'C:/Users/24706/Desktop/毕业设计/附件：5.毕业设计（论文）开题报告（学生用表）（更新）.docx'
OUT = r'D:/tcm-ft/outputs/开题报告_修改版_2026-12-07.docx'
TMP = r'D:/tcm-ft/outputs/_kaiti_spec_tmp.docx'

NEW = {
    "在模型选型上，7B及以上参数模型虽表现较好":
        "在模型选型上，本课题采用Qwen2.5-1.5B-Instruct作为基座模型。该模型为Qwen2架构的指令微调版本，"
        "参数量约15亿，包含28层Transformer层，隐藏层维度1536，注意力头数12、键值头数2，"
        "前馈网络中间维度8960，词表规模151936，支持最长32768个token的上下文，权重以bfloat16精度存储。"
        "该模型具备中文理解与指令跟随能力，本课题在其上进行LoRA微调与检索增强生成，"
        "构建知识来源可追溯的中医药知识问答系统。",

    "（2）基座模型选择与对比。":
        "（2）基座模型选择与对比。选用Qwen2.5-1.5B-Instruct作为微调对象，"
        "该模型为15亿参数、28层Transformer、隐藏维度1536、上下文长度32768个token的指令微调模型，"
        "具备中文理解与指令跟随能力，记录选型依据与对比结果。",

    "（3）基于LoRA/QLoRA的轻量微调。":
        "（3）基于LoRA/QLoRA的轻量微调。在自建中医药指令数据集上对Qwen2.5-1.5B-Instruct进行监督微调，"
        "采用低秩适配与4比特量化控制可训练参数规模，记录训练损失、验证损失、训练时长与适配器性能，"
        "使模型获得中医药术语敏感性与问答格式规范。",

    "（5）Web端问答系统集成与部署。":
        "（5）Web端问答系统集成与部署。基于后端服务与前端界面实现用户提问、答案生成、参考来源展示与历史记录查询功能，"
        "完成微调适配器与RAG检索器在系统中的协同调用，并在本地完成系统部署，不依赖云端API。",

    "国外关于检索增强生成与大语言模型的研究起步较早":
        "国外关于检索增强生成与大语言模型的研究起步较早，相关内容大致可分为三条线索："
        "检索增强生成的基本范式与评测方法、参数高效微调方法、以及中医药领域的大模型系统实践。",

    "在参数高效微调方面，Dettmers等[14]":
        "在参数高效微调方面，Dettmers等[14]提出QLoRA，通过4比特量化与低秩适配，在保持微调效果的同时降低训练开销，"
        "为本课题开展领域适配提供了方法依据。在中医药领域，Zhang等[15]提出HuatuoGPT，"
        "将蒸馏数据与真实医生问答数据结合进行监督微调，并训练奖励模型对齐，提升了医疗咨询场景中的回答质量。"
        "Zhong等[16]构建DFGLM-TCM系统，将知识驱动与经验驱动两条路线结合，兼顾中医诊疗知识的检索与临床经验的学习。"
        "Yan等[17]提出ShenNongDiet药膳推荐系统，采用图语义混合检索与证据约束生成，使推荐结果能够对应到明确依据。"
        "这些工作说明，检索与领域微调正被组合使用，但多面向临床诊疗或推荐任务，对知识型问答中二者各自的贡献缺少分离考察。",

    # 国内现状段：整段替换，去掉"资源受限"
    "在中医药大模型方面，李欣桐":
        "在中医药大模型方面，李欣桐等[7]总结了该领域的研究进展，将数据收集、指令微调和模型评测归纳为三项关键任务，"
        "并指出提示工程、检索增强生成和人类反馈强化学习是提升领域适应能力的常用手段。"
        "陈子佳等[8]分析了大语言模型在中医药领域的应用现状与面临挑战。在知识组织方面，张雪芹等[9]"
        "针对中医证据分散于古籍、医案和指南的问题，提出融合知识图谱与大语言模型的证据构建方法。"
        "赖鸿皓等[10]综述了医学知识图谱的构建与推理技术，为领域知识的规范化表示提供了参考。"
        "潘格言等[11]梳理了中医临床辅助诊疗从大语言模型到智能体的发展路径，魏旭煦等[12]讨论了数智技术在中医药传承创新中的作用。"
        "总体看，国内研究已覆盖知识构建、模型微调与应用评测等环节，但针对1.5B级小模型的系统实验仍较少。",

    # 述评段：整段替换，去掉"普通计算环境""消费级硬件"
    "综合上述文献可以看到，国内外研究已就检索增强":
        "综合上述文献可以看到，国内外研究已就检索增强能够缓解大语言模型幻觉、提高答案事实性形成共识[2][4][5][18]。"
        "同时，QLoRA等参数高效微调方法在保持模型效果的同时降低了领域适配开销，"
        "中医药领域也在知识组织、指令微调与系统应用方面积累了较多成果[7][9][11]。"
        "但现有工作仍留下三点可供本课题继续推进的空间。第一，多数中医药大模型系统依赖较大参数规模或知识图谱工程[15][16]，"
        "对1.5B级轻量模型在知识型问答上的表现关注不足。第二，微调与RAG常被作为整体方案报告，"
        "二者各自对答案完整性和幻觉抑制的贡献缺少统一条件下的分离评估，"
        "而RGB与RAGEval提供的多维指标[18][19]为开展这类比较创造了条件。第三，已有评测多面向临床辨证或处方推荐，"
        "面向中药功效、方剂组成、证候表现等知识型问题的可复核测试用例仍较少。据此，本课题拟以Qwen2.5-1.5B-Instruct"
        "为统一基座，在自建知识库与指令数据集上设置基座、仅微调、仅RAG、微调加RAG四组对照，"
        "围绕知识型问答考察微调与检索各自的边际作用，并参考RGB与RAGEval的指标思路构建评测方案。",

    # 研究方法段：去掉"普通计算环境"
    "文献研究法：梳理检索增强生成":
        "文献研究法：梳理检索增强生成、大语言模型评测与中医药知识库构建的相关文献[1-5][7][9][13][18][19]，明确技术选型依据与评价指标。"
        "实验研究法：设置基座、仅微调、仅RAG、微调加RAG四组对照，在可控条件下测量准确率、幻觉率、检索命中率与响应时间，"
        "以数据而非单一示例判断方案有效性。原型开发法：按软件工程流程完成需求分析、模块设计、编码实现与集成测试，交付可运行系统。"
        "比较分析法：对嵌入模型、检索返回数量、提示模板等关键设计变量进行小规模对比，确定适合本课题的配置组合。",
}

PARA_RE = re.compile(r'<w:p\b[^>]*>.*?</w:p>', re.S)
WT_RE = re.compile(r'(<w:t\b[^>]*>)(.*?)(</w:t>)', re.S)


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def main():
    with zipfile.ZipFile(SRC, 'r') as z:
        names = z.namelist()
        xml = z.read('word/document.xml').decode('utf-8')
        blobs = {n: z.read(n) for n in names if n != 'word/document.xml'}

    blocks = list(PARA_RE.finditer(xml))
    texts = [''.join(re.findall(r'<w:t\b[^>]*>(.*?)</w:t>', m.group(0), re.S)) for m in blocks]

    used = set()
    edits = []
    for anchor, val in NEW.items():
        hits = [i for i, t in enumerate(texts) if anchor in t]
        assert len(hits) == 1, f'锚点 [{anchor}] 命中 {len(hits)} 段'
        idx = hits[0]
        assert idx not in used, f'段落 {idx} 被多个锚点命中: {anchor}'
        used.add(idx)
        m = blocks[idx]
        tms = list(WT_RE.finditer(m.group(0)))
        assert len(tms) == 1, f'锚点 [{anchor}] 节点数 {len(tms)}，非单节点'
        new_block = m.group(0)[:tms[0].start(2)] + esc(val) + m.group(0)[tms[0].end(2):]
        edits.append((m.start(), m.end(), new_block))

    # 校验区间互不重叠
    spans = sorted((s, e) for s, e, _ in edits)
    for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
        assert e1 <= s2, f'区间重叠: {e1} > {s2}'

    for start, end, new_block in sorted(edits, key=lambda x: -x[0]):
        xml = xml[:start] + new_block + xml[end:]

    import xml.etree.ElementTree as ET
    ET.fromstring(xml)  # 写盘前强制校验

    with zipfile.ZipFile(TMP, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('word/document.xml', xml.encode('utf-8'))
        for n, b in blobs.items():
            z.writestr(n, b)
    shutil.copyfile(TMP, OUT)
    shutil.copyfile(TMP, SRC)
    os.remove(TMP)
    print('替换段落数:', len(edits))
    print('已写入:', OUT)
    print('已覆盖:', SRC)


if __name__ == '__main__':
    main()
