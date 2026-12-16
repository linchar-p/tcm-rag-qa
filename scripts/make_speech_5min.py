# -*- coding: utf-8 -*-
"""生成《开题答辩演讲稿（5分钟版）》docx。"""
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
import shutil, os

SECTIONS = [
    ("P1 封面", "约15秒", "各位老师好，我是黄丹，23数据科学与大数据技术2班。我的题目是《基于RAG的中医药知识智能问答系统设计与实现》，指导老师吴宗波老师。"),
    ("P2 选题背景", "约50秒", "选题来自一个具体问题：模型答得出，但用户看不出它对不对、依据在哪。我把它拆成三点，都有实测依据。一是答案指不出原文：358题拆出707句需要依据的断言，只有61.5%能在top5原文找到。二是急症分不清轻重：10条急症主诉，仅1条把“立即就医”放开头、1条提急救电话；6.9万块知识里“立即就医”出现0次。三是禁忌依据被替换：甘草配甘遂，原文有“不宜与甘草同用”却没用，改引两句查不到的话。所以我的落点是：检索管事实、微调管表达，答案能指回原文，急症先分级。"),
    ("P3 研究现状", "约15秒", "已有研究都认为RAG能缓解中医药幻觉，差距在知识组织和有限算力下的模块协同。我的切入点是：同一条件下四组对照，把微调和RAG的贡献分开。"),
    ("P4 研究目标", "约18秒", "目标有三条：答案逐句指回原文；急症按红旗征先分级、等级置顶；禁忌依据取自原文规则表。再加四组对照量化各自贡献。系统只作学习研究辅助，不作诊断依据。"),
    ("P5 技术路线", "约20秒", "路线分五层：数据层采集清洗分块，模型层做基座对比和QLoRA适配，检索层做BM25加向量混合、重排重打包，应用层做Web问答和依据面板，测试层做四组对照和显著性检验。"),
    ("P6 关键问题与措施", "约45秒", "措施对应三个问题。第一，句级溯源：答案拆句后逐句在top5找覆盖最高的一块，标块号和覆盖度，低于阈值标“无原文支撑”；358题上61.5%能指回，其余显式标出。第二，分诊层：按临床共识设14条红旗征规则，命中判L1立即急诊到L4居家，等级置顶并给触发词；实测急症10条全判L1，轻症10条判居家、0误报。第三，禁忌前置扫描：抽12组反畏规则、展开289个药对，命中给块号，“相反相成”的经典方单列例外。"),
    ("P7 已有进展·数据资产", "约18秒", "数据已就位：766份资料、2.6GB，切出68,868块知识；训练语料28,194条，术语表9,494条，评测集358题加800道选择题，训练与评测严格隔离。"),
    ("P8 已有进展·模型与检索", "约28秒", "微调用QLoRA、4bit、秩16，可训练参数18.46M、占1.18%，训3个epoch，损失2.549降到0.302，约20分钟。检索主干是BM25加向量RRF、重排重打包，术语召回0.4561；判别度为负的分类器已弃用。"),
    ("P9 阶段成果", "约40秒", "同一组120题上看：改善前截断率47.5%；格式对齐后截断降到0.83%，覆盖率从0.222升到0.373，答案长度64.9升到231.1字；提纯后覆盖率0.389，幻觉密度14.43降到6.29每千字。四组对照里微调提升覆盖率约0.06，RAG降低幻觉密度1.5到2个每千字。提速版快了10倍，但358题配对检验不显著，我不当结论。"),
    ("P10 后续安排", "约18秒", "后续：12月到2月完成系统开发和四组对照，3到4月做测试和论文，5月整理证据链答辩。局限是1.5B基座和8GB硬件的上限。汇报到此，请老师批评指正。"),
]


def set_font(run, size=12, bold=False, color=None, name="宋体"):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Pt(72)
    sec.top_margin = sec.bottom_margin = Pt(72)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("开题答辩演讲稿"), 18, True, (0x1F, 0x3A, 0x5F), "黑体")

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("《基于RAG的中医药知识智能问答系统设计与实现》· 5分钟版"), 11, False, (0x44, 0x55, 0x66))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("全稿约1070个口播音节，按每分钟240音节计约4分30秒，留约30秒机动。"), 10.5, False, (0x88, 0x88, 0x88))

    for title, dur, text in SECTIONS:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(2)
        set_font(p.add_run(f"【{title}】"), 12, True, (0x1F, 0x3A, 0x5F), "黑体")
        set_font(p.add_run(f"  {dur}"), 10.5, False, (0x88, 0x88, 0x88))

        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.first_line_indent = Pt(24)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        set_font(p.add_run(text), 12)

    out = r"D:\tcm-ft\outputs\开题答辩演讲稿_5分钟版_2026-12-15.docx"
    doc.save(out)
    desk = r"C:\Users\24706\Desktop\开题答辩演讲稿_5分钟版.docx"
    shutil.copyfile(out, desk)
    print("saved:", out, os.path.getsize(out), "bytes")
    print("copy :", desk, os.path.getsize(desk), "bytes")


if __name__ == "__main__":
    main()
