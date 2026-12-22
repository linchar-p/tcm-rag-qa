# -*- coding: utf-8 -*-
"""按《泉州信息工程学院科创实战项目手册》空白模板填写任务书与附件材料清单。

用法：
    python scripts/build_project_manual.py
    python scripts/build_project_manual.py --template docs/templates/科创实战项目手册_空白模板.docx \
        --out docs/交付文档/科创实战项目手册_2026-12-22.docx

做法：保留模板封面的学校标识、版式与“导师评分表”（留空由导师填写），
只替换任务书表格中“内容与要求 / 主要工作条件 / 训练进度安排 / 参考资料与文献 /
其他说明”五个单元格的占位文字，并填写附件材料清单的“是否提交”列。
正文格式与模板一致：一级标题黑体 14pt、正文仿宋_GB2312 12pt、首行缩进 2 字符、
行距固定值 22 磅。
"""

import argparse
import os
import re
import shutil

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_TEMPLATE = os.path.join(ROOT, "docs", "templates", "科创实战项目手册_空白模板.docx")
DEFAULT_OUT = os.path.join(ROOT, "docs", "交付文档", "科创实战项目手册_2026-12-22.docx")

LINE_PT = 22          # 固定行距 22 磅（与模板一致）
BODY_SIZE = 12        # 正文小四
H1_SIZE = 14          # 一级标题四号


# ----------------------------------------------------------------------------
# 文本格式工具
# ----------------------------------------------------------------------------
def set_run(run, size=BODY_SIZE, bold=False, east="仿宋_GB2312"):
    """设置 run 的字号、粗体与中西文字体。"""
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = "Times New Roman"
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")
    rfonts.set(qn("w:eastAsia"), east)


def clear_cell(cell):
    """删除单元格内全部段落（保留 tcPr 等属性）。"""
    tc = cell._tc
    for p in tc.findall(qn("w:p")):
        tc.remove(p)


def compact_spaces(s):
    """去掉数字、符号、字母与中文/彼此之间的无意义混排空格，保留英文词组、
    版本号、参考文献 GB/T 7714 标点空格与 URL 内的有意义空格。仅用于正文。"""
    sp = r"[ \u3000]+"
    ch = r"[\u4e00-\u9fff]"
    op = r"≥≤→←+−×÷=<>%~"
    unit = r"(?:GB|MB|KB|TB|GHz|MHz|Hz)"
    s = re.sub(r"(?<=%s)%s(?=[0-9A-Za-z%s])" % (ch, sp, op), "", s)
    s = re.sub(r"(?<=[0-9A-Za-z%s])%s(?=%s)" % (op, sp, ch), "", s)
    s = re.sub(r"(?<=[%s])%s(?=[0-9A-Za-z])" % (op, sp), "", s)
    s = re.sub(r"(?<=[0-9A-Za-z])%s(?=[%s])" % (sp, op), "", s)
    s = re.sub(r"(?<=[0-9])%s(?=%s(?![A-Za-z]))" % (sp, unit), "", s)
    return s


def add_par(cell, text, kind="body"):
    """向单元格追加一段：h1=黑体14pt，h2=加粗仿宋12pt，body=仿宋12pt。"""
    text = compact_spaces(text)
    p = cell.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = Pt(LINE_PT)
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    if kind == "h1":
        pf.first_line_indent = Pt(28)   # 2 字符 × 14pt
        set_run(p.add_run(text), size=H1_SIZE, bold=False, east="黑体")
    elif kind == "h2":
        pf.first_line_indent = Pt(24)   # 2 字符 × 12pt
        set_run(p.add_run(text), size=BODY_SIZE, bold=True, east="仿宋_GB2312")
    else:
        pf.first_line_indent = Pt(24)
        set_run(p.add_run(text), size=BODY_SIZE, bold=False, east="仿宋_GB2312")
    return p


def fill_cell(cell, blocks):
    """清空单元格后按 blocks=[(kind, text), ...] 重新写入。"""
    clear_cell(cell)
    for kind, text in blocks:
        add_par(cell, text, kind)


# ----------------------------------------------------------------------------
# 任务书正文内容（与工程内证据文件口径一致，见 docs/ 交付文档）
# ----------------------------------------------------------------------------
CONTENT_BLOCKS = [
    ("h1", "一、教学目标"),
    ("body", "通过本项目，使学生掌握检索增强生成（RAG）的基本原理与完整实现流程，包括中医药知识库构建、向量检索与重排、面向领域的指令数据构建、基于 QLoRA 的轻量大模型微调、规则层安全约束与端到端评测方法；熟练使用 Python、PyTorch、Transformers、PEFT、bitsandbytes、Gradio 等工具链，在 8 GB 显存单卡环境下完成模型训练、推理部署与系统集成；具备将领域问题拆解为可量化指标、用对照实验定位瓶颈、以可复核证据支撑结论的工程研究能力；为毕业设计（论文）完成选题论证、系统实现、实验分析与规范文档撰写奠定基础。"),

    ("h1", "二、项目概况"),
    ("h2", "1. 项目概述"),
    ("body", "本项目面向中医药知识学习与问答场景，设计并实现一个基于 RAG 的中医药知识智能问答系统。系统以 766 份中医药资料（2.61 GB）构建的 68,868 个知识块为知识来源，以 Qwen2.5-1.5B-Instruct 为基座模型，采用 QLoRA（4bit NF4，r=16，α=32，dropout=0.05，学习率 2e-4）进行领域微调；检索端由 bge-base-zh-v1.5 做向量召回（top10）、bge-reranker-v2-m3 做交叉编码器精排（top5）；生成前后接入纯规则的分诊层与推理依据层，形成“检索管事实、微调管表达、规则层管安全”的分工。系统以 Gradio 三标签页面（智能问答、历史记录、系统说明）在本地浏览器运行：答案逐句标出可指回 top5 原文的依据，急症按红旗征先分级并置顶提示立即就医或拨打 120，配伍禁忌（十八反、十九畏）优先给出原文出处。系统仅用于中医药知识学习研究与辅助问答，不作为医疗诊断依据。"),
    ("h2", "2. 训练环境与资源概述"),
    ("body", "（1）硬件环境：13th Gen Intel Core i9-13900HX（24 核 32 线程），内存 16 GB，NVIDIA GeForce RTX 4060 Laptop GPU（8 GB 显存，驱动 591.86），Windows 11 64 位；全流程在单卡 8 GB 显存内完成，推理阶段峰值显存约 4.5 GB。"),
    ("body", "（2）软件环境：Python 3.12.7，PyTorch 2.6.0（CUDA 12.4），Transformers 5.19.0，PEFT 0.21.2，bitsandbytes 0.50.2，Accelerate 1.15.0，Gradio 6.30.0，NumPy 2.5.2，Pandas 3.0.6；完整依赖见 requirements.txt（110 个包）。"),
    ("body", "（3）模型资源：Qwen2.5-1.5B-Instruct（约 15.4 亿参数，28 层，隐藏维 1536）、bge-base-zh-v1.5（768 维中文向量模型）、bge-reranker-v2-m3（重排模型），三者合计约 5.5 GB，全部本地离线运行，不依赖云端 API。"),
    ("body", "（4）数据资源：中医药资料 766 份（2.61 GB）；知识块 68,868 块；指令语料 28,194 条；领域术语 9,494 条；生成式评测集 358 题、选择题评测集 800 题（评测集与训练语料严格隔离，不进训练、不进检索索引）；证型条目 283 条（263 条带舌脉）；反畏规则 12 组 289 药对；分诊规则 14 条；口语症状别名 70 条。"),
    ("body", "（5）代码与协作：Git 仓库（GitHub 公开，main 与 feature/triage-layer 双分支，提交与合并记录可追溯），Python 脚本 81 个、约 1.23 万行。"),
    ("h2", "3. 需解决的关键问题"),
    ("body", "前期实测确认三个具体问题：（1）答案指不出原文——358 题答案共拆出 707 个需依据的断言句，仅 435 句（61.5%）能在 top5 原文中定位出处；（2）急症分级失准——10 条急症主诉中，改进前仅 1 条把“立即就医”放在答案开头、1 条提及急救电话 120，卒中主诉生成的 404 字答案通篇无“就医”“急诊”字样，而知识库中“立即就医”“急诊指征”一类可执行分诊表述为 0 块；（3）禁忌依据被替换——甘草与甘遂案例中，top5 已有“不宜与甘草同用”的原文，答案未采用，另引两句原文查不到的话。此外，早期微调因训练样本过少（194 条）且训练格式与推理格式不一致，出现“回答塌缩”（答案显著变短、截断率明显升高）。"),
    ("h2", "4. 技术路线"),
    ("body", "系统采用“数据层—检索层—生成层—核验层—交互层”五层结构。离线侧完成资料清洗分块、向量索引构建、规则表与评测集建设；在线链路为：用户提问 → 分诊层红旗征前置判定 → bge 向量召回 top10 → bge-reranker 精排 top5（反向拼接，最相关块置于上下文末尾）→ Qwen2.5-1.5B-Instruct 加载 QLoRA 适配器生成 → 句级溯源、证候鉴别与反畏药对扫描 → 页面展示并写入 SQLite 历史记录。训练侧采用 QLoRA 4bit NF4 格式对齐重训，以“纯基座、仅 RAG、仅微调、微调+RAG”四臂对照和逐轮训练评测筛选最优轮次（第 3 轮 ep003），并以配对 bootstrap（10,000 次）与 Wilcoxon 符号秩检验判断差异是否显著。评测集固定为 358 题（seed=20261110），在同一口径下比较四个实验臂，逐题明细与显著性检验结果均以 JSON 落盘、可逐题复核。终版全量 358 题指标为：术语覆盖率 0.3792、ROUGE-L 25.58、幻觉词/答案 1.1480、截断率 0.28%、综合分 0.8966。"),

    ("h1", "三、训练内容"),
    ("h2", "1. 知识与运用"),
    ("body", "（1）检索增强生成原理：理解检索与生成的分工、向量检索与交叉编码器重排的差异、上下文打包顺序对生成的影响，以及“检索管事实、微调管表达、规则层管安全”的架构取舍。"),
    ("body", "（2）领域微调方法：理解 QLoRA 的 4bit NF4 量化与低秩适配原理，掌握训练格式与推理格式对齐对避免“回答塌缩”的作用，能解释超参数（r、α、dropout、学习率、轮次）的含义。"),
    ("body", "（3）评测与统计方法：掌握术语覆盖率、ROUGE-L、幻觉词/答案、截断率、Hit@3、MRR 与综合分（2×术语覆盖率 + ROUGE-L/100 − 截断率 − 幻觉词/答案÷10）的定义与口径；掌握配对 bootstrap 与 Wilcoxon 符号秩检验；理解评测集与训练集隔离的必要性。"),
    ("body", "（4）中医药领域知识：了解证—症—舌脉的对应关系、十八反与十九畏等配伍禁忌、急症红旗征与就医优先级，明确辨证论治与用药禁忌的严谨性要求。"),
    ("h2", "2. 技术与技能"),
    ("body", "（1）数据工程：完成 766 份资料的解析、清洗与分块（68,868 个知识块）；构建领域术语表（9,494 条）、证型库（283 条）、反畏规则（12 组 289 药对）、分诊规则（14 条，L1–L4 四级）与口语症状别名表（70 条）。"),
    ("body", "（2）检索与训练：构建 68,868×768 向量索引；实现 BM25 与向量 RRF 融合、bge-reranker 精排与反向拼接；完成 R1、R2、R3-fast 多轮 QLoRA 重训与 10 轮逐轮训练评测（原定 50 轮，先跑 10 轮观察趋势，第 10 轮自动停止），完成适配器落盘与模型合并。"),
    ("body", "（3）系统开发：实现 Gradio 三标签页面；实现句级溯源（字符二元组覆盖率，阈值 0.30）、证候鉴别并列候选、反畏药对扫描、分诊分级卡片；实现 SQLite 历史记录的检索、CSV 导出与清空；实现展示层文本清洗（去除公式符号与重复片段）。"),
    ("body", "（4）评测与验证：完成 358 题全量四臂评测、逐题明细落盘、三组配对显著性检验；完成 40 条测试用例与 10 条缺陷跟踪；完成部署环境自检（24 项）与三项核心功能的实测演示。"),
    ("body", "（5）工程规范：使用 Git 进行分支管理与语义化提交；编写 README、依赖锁定（requirements.txt 与 requirements-docker.txt）、Dockerfile 与 docker-compose.yml、一键启动脚本；使用脚本化工具链生成 Word/PDF 交付文档，保证文档数字与证据文件一致。"),
    ("h2", "3. 文化与素养"),
    ("body", "（1）安全边界意识：明确系统仅作中医药知识学习研究辅助、不作医疗诊断依据；急症场景坚持安全优先，红旗征一经命中即置顶提示立即就医或拨打 120。"),
    ("body", "（2）实事求是的科研态度：阴性结果如实记录（语料清洗复测、推理端术语引导、训练端术语对齐均未带来显著改善）；代理指标、小样本自检与泛化局限如实标注，不夸大结论。"),
    ("body", "（3）学术诚信与数据合规：评测集与训练语料严格隔离；答案依据必须可指回知识库原文，不虚构出处；引用标注规范，实验数据全部保留可复核的 JSON/JSONL 证据。"),
    ("body", "（4）中医药文化传承：在资料整理与系统设计中体会中医药辨证论治、配伍禁忌的严谨传统，用可核对的技术手段服务中医药知识的规范传播。"),
    ("h2", "4. 工程实践与协作"),
    ("body", "按周提交阶段汇报材料（阶段汇报 PPT 7 份及周报），保持 Git 提交记录清晰可追溯；关键结论均落盘证据文件（指标 JSON、逐题明细 JSONL、说明文档）；交付文档与代码口径统一（Python 版本、适配器版本、指标数字一致）。"),

    ("h1", "四、训练成果"),
    ("h2", "1. 过程成果要求及考核标准"),
    ("body", "（1）过程材料：每周提交 1 份周报或阶段汇报，写明本周任务、完成情况、存在问题与下周计划，时间间隔不大于 1 周；代码仓库提交频率合理，具有分支与合并记录（main、feature/triage-layer），README 完整；开题报告、需求分析文档、系统设计文档在中期节点前完成。"),
    ("body", "（2）阶段证据：知识库与索引构建记录、358 题评测集、逐轮训练与评测日志（outputs/exp50/epoch_metrics_full358.jsonl 等）、三组配对显著性检验结果（sig_*.json）、推理依据层与分诊层证据文件（outputs/reason_layer/证据_*.json）齐全、可逐题复核。"),
    ("body", "（3）考核标准：过程性考核 30 分，其中组织纪律与出勤 10 分、周报与里程碑 10 分、代码仓库与团队协作 10 分；要求过程材料齐全、推进按周可查、个人贡献可说明。"),
    ("h2", "2. 最终成果要求及考核标准"),
    ("body", "（1）可运行系统：在 Windows + RTX 4060 Laptop 8 GB 环境可本地启动（venv 虚拟环境 + scripts/web_demo.py 或 deploy/start_web.bat），部署环境自检 24 项全部通过，首页可正常访问；核心功能实测通过：普通知识问答（“人参的功效”逐句溯源 5/5）、配伍禁忌提示（“甘草和甘遂能一起用吗”命中十八反原文 c0033641）、急症分诊（卒中红旗征置顶“立即急诊（拨打 120）”）、历史记录查询/导出/清空。"),
    ("body", "（2）量化指标（全量 358 题，终版 ep003）：术语覆盖率 ≥ 0.35（实测 0.3792）、ROUGE-L ≥ 24（实测 25.58）、幻觉词/答案 ≤ 1.20（实测 1.1480）、截断率 ≤ 1%（实测 0.28%）、综合分 ≥ 0.85（实测 0.8966）；句级溯源覆盖率 ≥ 60%（实测 61.53%，阈值 0.30）；分诊急症 10/10 置顶且行动含 120 提示，轻症 10/10 判定为 L4 且无误报；配对显著性检验显示终版相对纯基座、仅 RAG 在术语覆盖率与 ROUGE-L 上显著变好。"),
    ("body", "（3）交付文档：开题报告、需求分析文档、系统设计文档、源代码与运行说明、测试用例与测试报告、部署文档与部署包、用户手册（Word/PDF）齐备；README 与公开代码仓库 https://github.com/linchar-p/tcm-rag-qa 可访问；按学院要求完成项目报告、答辩 PPT 与 3–5 分钟演示视频。"),
    ("body", "（4）考核标准：成果性考核 50 分（需求分析与系统设计 10 分、功能实现与代码质量 15 分、测试与部署 8 分、文档与成果材料 12 分、创新性与实用性 5 分），答辩考核 20 分；要求功能完整、测试可复现、文档与实现一致。"),
]

WORK_CONDITIONS = [
    "1. 硬件设备：个人计算机 1 台（13th Gen Intel Core i9-13900HX，24 核 32 线程；内存 16 GB；NVIDIA GeForce RTX 4060 Laptop GPU，8 GB 显存，驱动 591.86；Windows 11 64 位）。",
    "2. 软件环境：Python 3.12.7；PyTorch 2.6.0（CUDA 12.4）、Transformers 5.19.0、PEFT 0.21.2、bitsandbytes 0.50.2、Accelerate 1.15.0、Gradio 6.30.0、NumPy 2.5.2、Pandas 3.0.6 等，依赖快照见工程根目录 requirements.txt（110 个包）。",
    "3. 模型资源：Qwen2.5-1.5B-Instruct（约 15.4 亿参数）、bge-base-zh-v1.5（向量模型）、bge-reranker-v2-m3（重排模型），合计约 5.5 GB，全部本地离线运行，不依赖云端 API。",
    "4. 数据资源：中医药资料 766 份（2.61 GB）；知识块 68,868 块；指令语料 28,194 条；领域术语 9,494 条；生成式评测集 358 题、选择题评测集 800 题；证型 283 条；反畏规则 12 组 289 药对；分诊规则 14 条。",
    "5. 开发与协作工具：Git / GitHub 公开仓库（main、feature/triage-layer 分支）、命令行终端与 Visual Studio Code、Microsoft Word（文档排版与 PDF 导出）。",
]

SCHEDULE = [
    "1、第 1 周：文献调研与选题论证。精读检索增强生成与中医药大模型相关文献，确定“基于 RAG 的中医药知识智能问答系统”选题，明确“答案可逐句核对、急症先分级、禁忌有原文出处”的建设目标，完成选题申请。",
    "2、第 2 周：资料整理与知识库建设。收集整理中医药资料 766 份（2.61 GB），完成解析、清洗与分块，形成 68,868 个知识块；构建领域术语表 9,494 条。",
    "3、第 3 周：模型选型与 QLoRA 首轮微调。在 8 GB 显存环境下对比候选基座，选定 Qwen2.5-1.5B-Instruct，完成 4bit NF4 QLoRA（r=16，α=32）首轮微调，打通训练与本地推理链路。",
    "4、第 4 周：语料建设与微调对比。整理指令语料 28,194 条，完成六类语料来源的微调对比实验，形成阶段汇报。",
    "5、第 5 周：评测方案与评测集建设。制定检索—生成分层评测方案，建设生成式评测集 358 题、选择题评测集 800 题，确立与训练语料严格隔离的口径。",
    "6、第 6 周：文献精读与四组自有实验。精读核心论文并完成四组自有实验对照，梳理技术路线图。",
    "7、第 7 周：双模块消融与根因定位。开展 2×2 双模块消融（120 题），定位“回答塌缩”的根因是训练样本过少（194 条）与训练、推理格式错配，确定以格式对齐重训替代提示词修补。",
    "8、第 8 周：格式对齐重训。按“参考资料+问题→依据资料的答案”格式重建训练数据，完成 R1（1,500 条）、R2（1,596 条）重训，回答长度与截断率恢复正常；同时如实记录语料清洗、术语引导等阴性结果。",
    "9、第 9 周：指标归因与高效重训。完成未微调基座基线补测与指标影响因素归因，完成 R3-fast（1,200 条、1 轮、150 步）高效重训及全量 358 题对照。",
    "10、第 10 周：开题材料准备。撰写开题报告、答辩 PPT 与演讲稿，按“三个具体问题—对应措施—可核对证据”重写选题背景，并完成 PPT 数据口径核对。",
    "11、第 11 周：开题答辩与意见整改。完成开题答辩，按导师意见补充指标公式方向说明、阶段方法与数据台账，对齐开题报告与阶段成果数据口径。",
    "12、第 12 周：推理依据层开发。实现句级溯源（阈值 0.30）、证候鉴别并列与反畏药对扫描，完成 358 题溯源证据落盘（707 个断言句，61.5% 可指回原文）与多轮约束对照。",
    "13、第 13 周：急症分诊层开发。整理 14 条红旗征与 L1–L4 四级分诊规则表，实现含否定检测的分级判定与置顶卡片；急症 10/10 置顶并含 120 提示、轻症 10/10 无误报，完成换说法泛化自检并如实标注其局限。",
    "14、第 14 周：逐轮训练评测与显著性检验。完成 10 轮逐轮训练与 358 题全量四臂评测，确定第 3 轮 ep003 为综合最优；完成 ep003 与 ep010、纯基座、仅 RAG 的三组配对 bootstrap 与 Wilcoxon 显著性检验。",
    "15、第 15 周：系统集成与设计文档。网页切换至终版 ep003 适配器，完成分诊卡片、依据展示清洗与历史记录功能联调；编写需求分析文档、系统设计文档并生成 Word/PDF。",
    "16、第 16 周：测试、部署、手册与结题材料。编写测试用例与测试报告（40 条用例、10 条缺陷跟踪）、部署文档与部署包、用户手册、源代码与运行说明；完成环境自检 24 项与三项核心功能实测；整理工程目录与 Git 仓库，准备结题与答辩材料。",
]

REFERENCES = [
    "[1] 罗文, 王厚峰. 大语言模型评测综述[J]. 中文信息学报, 2024, 38(1): 1-23.",
    "[2] 吴璇, 付涛. 检索增强生成技术研究综述[J]. 计算机工程与应用, 2025, 61(20): 19-35.",
    "[3] 刘雪颖, 云静, 李博, 等. 基于大型语言模型的检索增强生成综述[J]. 计算机工程与应用, 2025, 61(13): 1-25.",
    "[4] 李欣桐, 马素芬, 张丰聪, 等. 中医药领域大语言模型的研究进展与应用前景[J]. 南京中医药大学学报, 2024, 40(12): 1393-1403.",
    "[5] 陈子佳, 彭文茜, 张德政, 等. 大语言模型在中医药领域的应用、挑战与前景[J]. 协和医学杂志, 2025, 16(1): 83-89.",
    "[6] 张雪芹, 赵芸, 刘杰, 等. 融合知识图谱与大语言模型的中医证据构建方法[J]. 兰州大学学报(医学版), 2026, 52(4): 58-67.",
    "[7] Lewis P, Perez E, Piktus A, et al. Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks[C]//Advances in Neural Information Processing Systems. 2020, 33: 9459-9474.",
    "[8] Dettmers T, Pagnoni A, Holtzman A, et al. QLoRA: Efficient Finetuning of Quantized LLMs[C]//Advances in Neural Information Processing Systems. 2023, 36.",
    "[9] Zhong R, Liu D, Dai Y, et al. DFGLM-TCM: an integrated knowledge-and experience-driven large language model system for Traditional Chinese Medicine practice[J]. Chinese Medicine, 2026, 21: 215.",
    "[10] Chen J, Lin H, Han X, et al. Benchmarking Large Language Models in Retrieval-Augmented Generation[C]//Proceedings of the AAAI Conference on Artificial Intelligence. 2024.",
    "[11] Zhu K, Luo Y, Xu D, et al. RAGEval: Scenario Specific RAG Evaluation Dataset Generation Framework[C]//Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers). 2025: 8520-8544.",
    "[12] Qwen Team. Qwen2.5 Technical Report[EB/OL]. arXiv:2412.15115, 2024.",
    "[13] 中医药资料：中医药教材、中药与方剂、临床各科参考资料等 766 份（2.61 GB），项目目录 中医药资料/；项目内 参考文献/ 目录另存 19 篇核心参考文献 PDF。",
    "[14] 项目代码仓库与交付文档：https://github.com/linchar-p/tcm-rag-qa （含 README、docs/交付文档/ 下各交付文档、docs/指标口径说明.md 与 docs/阶段方法与数据台账.md）。",
    "[15] 模型与框架文档：Qwen2.5-1.5B-Instruct 模型卡；BAAI bge-base-zh-v1.5、bge-reranker-v2-m3 模型说明；PyTorch、Hugging Face Transformers、PEFT、bitsandbytes、Gradio 官方文档。",
]

OTHER_NOTES = [
    "1. 项目性质与分工：本项目为校内自主选题，个人独立完成，未设主项目；从资料整理、模型微调、系统开发到测试与文档均由本人独立完成。",
    "2. 完成情况：截至 2026 年 12 月 22 日，任务书所列训练内容已全部完成；全量 358 题评测的最优轮次为第 3 轮（ep003），系统在 RTX 4060 Laptop 8 GB 环境本地运行，部署环境自检 24 项全部通过；代码仓库与交付文档位置见第 3 条。",
    "3. 附件材料对应关系：第 1 项即本手册；第 2 项为阶段汇报 PPT 7 份（2026-10-14 至 2026-12-11，存于桌面“PPT汇报”文件夹）及周报 1 份（reports/周报/2026-12-16.md），其余周次以汇报 PPT 代替书面周报，故记为“部分提交”；第 4 项为公开仓库 https://github.com/linchar-p/tcm-rag-qa ；第 6–11 项依次为需求分析文档_2026-12-18、系统设计文档_2026-12-19、源代码与运行说明_2026-12-22、测试用例与测试报告_2026-12-22、部署文档与部署包_2026-12-22（另含部署包_2026-12-22.zip）、用户手册_2026-12-22，均存于 docs/交付文档/；第 5、15 项因个人独立完成不适用；第 12–14 项为结题前继续完成并提交的材料。",
    "4. 口径与限制：Dockerfile 与 docker-compose.yml 已编写，但开发机未安装 Docker，未执行镜像构建验证；分诊层换说法泛化自检 9 条为补入同义词后所得，不代表真实泛化水平；句级溯源覆盖率 61.53% 是阈值 0.30 的字符二元组覆盖率代理指标，非人工标注结论；知识库存在覆盖边界（如“头晕咳嗽怎么办”类泛化问题溯源率低）。系统仅作中医药知识学习研究与辅助问答使用，不作为医疗诊断依据。",
    "5. 进度安排按周次编排（每项间隔 1 周），具体起止日期以学院下达与完成的日期为准。",
]

# 附件材料清单第 4 列“是否提交”的取值（按序号 1–17）
SUBMIT_STATUS = {
    1: "已提交", 2: "部分提交", 3: "学院掌握", 4: "已提交", 5: "不适用",
    6: "已提交", 7: "已提交", 8: "已提交", 9: "已提交", 10: "已提交",
    11: "已提交", 12: "待提交", 13: "待提交", 14: "待提交", 15: "不适用",
    16: "暂无", 17: "已准备",
}

FOOTNOTE = "注：已提交材料位于 D:\\tcm-ft\\docs\\交付文档\\ 与公开代码仓库 https://github.com/linchar-p/tcm-rag-qa ；各附件对应文件名与说明见任务书“其他说明”。"


# ----------------------------------------------------------------------------
# 填写逻辑
# ----------------------------------------------------------------------------
def build(template, out):
    doc = Document(template)
    t_task = doc.tables[0]   # 任务书
    t_score = doc.tables[1]  # 导师评分表（保持空白，由导师填写）
    t_list = doc.tables[2]   # 附件材料清单

    # 主项目名称 / 主项目编号
    for cell, val in ((t_task.cell(1, 1), "—（自主选题，独立完成）"), (t_task.cell(1, 3), "—")):
        p = cell.paragraphs[0]
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
        run = p.add_run(val)
        run.font.size = Pt(BODY_SIZE)
        run.font.name = "仿宋"
        rpr = run._element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.insert(0, rfonts)
        rfonts.set(qn("w:eastAsia"), "仿宋")

    # 五个正文单元格
    fill_cell(t_task.cell(3, 0), CONTENT_BLOCKS)
    fill_cell(t_task.cell(5, 0), [("body", x) for x in WORK_CONDITIONS])
    fill_cell(t_task.cell(7, 0), [("body", x) for x in SCHEDULE])
    fill_cell(t_task.cell(9, 0), [("body", x) for x in REFERENCES])
    fill_cell(t_task.cell(11, 0), [("body", x) for x in OTHER_NOTES])

    # 栏目标题行与其下内容行保持同页，避免标题孤挂在页底。
    # 注：“内容与要求”行（row 2）不加，否则其下超大内容行会把整张表格推到下一页、留下大片空白。
    for row_idx in (4, 6, 8, 10):
        for p in t_task.cell(row_idx, 0).paragraphs:
            p.paragraph_format.keep_with_next = True

    # 附件材料清单“是否提交”列
    for row_idx in range(1, len(t_list.rows)):
        cell = t_list.cell(row_idx, 3)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in list(p.runs):
            r._element.getparent().remove(r._element)
        val = SUBMIT_STATUS.get(row_idx, "")
        run = p.add_run(val)
        run.font.size = Pt(BODY_SIZE)
        run.font.name = "宋体"
        rpr = run._element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.insert(0, rfonts)
        rfonts.set(qn("w:eastAsia"), "宋体")

    # 附件清单表下加一行说明
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.left_indent = Pt(0)
    run = p.add_run(FOOTNOTE)
    run.font.size = Pt(10.5)
    run.font.name = "宋体"
    rpr = run._element.get_or_add_rPr()
    rfonts = OxmlElement("w:rFonts")
    rfonts.set(qn("w:eastAsia"), "宋体")
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")
    rpr.insert(0, rfonts)

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    doc.save(out)
    return doc


def main():
    ap = argparse.ArgumentParser(description="填写科创实战项目手册")
    ap.add_argument("--template", default=DEFAULT_TEMPLATE)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    if not os.path.exists(args.template):
        raise SystemExit("找不到模板：%s" % args.template)
    build(args.template, args.out)
    print("saved", args.out)
    print("blocks: content=%d conditions=%d schedule=%d refs=%d notes=%d" % (
        len(CONTENT_BLOCKS), len(WORK_CONDITIONS), len(SCHEDULE), len(REFERENCES), len(OTHER_NOTES)))


if __name__ == "__main__":
    main()
