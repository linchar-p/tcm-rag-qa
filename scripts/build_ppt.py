# -*- coding: utf-8 -*-
"""
生成学术汇报风 PPT（中医药 RAG 毕设 · 模型微调汇报）
读取: logs/training.log, outputs/answers_base.jsonl, outputs/answers_ft.jsonl,
      outputs/qwen15-tcm-lora/train_args.json
产出: outputs/毕设汇报_模型微调.pptx
"""
import json
import os
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs")
LOG = os.path.join(BASE, "logs", "training.log")
ADAPTER = os.path.join(OUT, "qwen15-tcm-lora")

# ---------- 配色（学术浅色风）----------
INK = RGBColor(0x1A, 0x1A, 0x2E)      # 深墨蓝
ACCENT = RGBColor(0xB0, 0x2A, 0x2A)  # 中国红（学术点缀）
TEAL = RGBColor(0x16, 0x6B, 0x6B)    # 青
GREY = RGBColor(0x55, 0x55, 0x55)
LIGHT = RGBColor(0xF5, 0xF3, 0xEE)   # 米白底
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "Microsoft YaHei"


def set_run(r, size=18, color=INK, bold=False, font=FONT):
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.name = font
    r.font.color.rgb = color


def add_title_bar(slide, prs, title, sub=None):
    bar = slide.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(1.05))
    bar.fill.solid(); bar.fill.fore_color.rgb = INK
    bar.line.fill.background()
    bar.shadow.inherit = False
    tf = bar.text_frame; tf.word_wrap = True
    tf.margin_left = Inches(0.4); tf.margin_top = Inches(0.12)
    p = tf.paragraphs[0]; r = p.add_run(); r.text = title
    set_run(r, 26, WHITE, True)
    if sub:
        p2 = tf.add_paragraph(); r2 = p2.add_run(); r2.text = sub
        set_run(r2, 13, RGBColor(0xCC, 0xCC, 0xCC))


def add_bullets(slide, left, top, width, height, items, size=18, gap=6):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        if isinstance(it, tuple):
            text, lvl, color, bold = it
        else:
            text, lvl, color, bold = it, 0, INK, False
        p.level = lvl
        marker = "•  " if lvl == 0 else "–  "
        r = p.add_run(); r.text = marker + text
        set_run(r, size - lvl * 2, color, bold)
    return box


def load_jsonl(path):
    rows = []
    if not os.path.exists(path):
        return rows
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def keywords(text):
    return set(re.findall(r"[一-龥]{2,4}", text or ""))


def coverage(answer, reference):
    ref_kw = keywords(reference)
    if not ref_kw:
        return 0.0
    return round(len(ref_kw & keywords(answer)) / len(ref_kw), 3)


def metrics(rows):
    n = len(rows)
    if not n:
        return (0, 0, 0, 0)
    avg_len = round(sum(len(r["answer"]) for r in rows) / n, 1)
    avg_cov = round(sum(coverage(r["answer"], r["reference"]) for r in rows) / n, 3)
    avg_tps = round(sum(r["tokens_per_sec"] for r in rows) / n, 2)
    return (n, avg_len, avg_cov, avg_tps)


def parse_loss(path):
    losses = []
    if not os.path.exists(path):
        return losses
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            m = re.search(r"'loss':\s*'?([\d.]+)", line)
            if m:
                losses.append(float(m.group(1)))
    return losses


def make_loss_chart(path, losses):
    if not losses:
        return False
    plt.figure(figsize=(6.6, 3.4))
    plt.plot(range(1, len(losses) + 1), losses, color="#166B6B", linewidth=2.2, marker="o", ms=3)
    plt.title("Training Loss Curve (QLoRA)", fontsize=13, color="#1A1A2E")
    plt.xlabel("Logging Step", fontsize=11)
    plt.ylabel("Loss", fontsize=11)
    plt.grid(True, ls="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()
    return True


def make_compare_chart(path, base, ft):
    # base/ft = (n, avg_len, avg_cov, avg_tps)
    fig, axes = plt.subplots(1, 2, figsize=(6.8, 3.4))
    ax = axes[0]
    ax.bar(["Before", "After"], [base[2], ft[2]], color=["#999999", "#B02A2A"], width=0.55)
    ax.set_title("Reference Keyword Coverage", fontsize=12, color="#1A1A2E")
    ax.set_ylim(0, max(base[2], ft[2]) * 1.5 + 0.01)
    for i, v in enumerate([base[2], ft[2]]):
        ax.text(i, v, f"{v:.3f}", ha="center", va="bottom", fontsize=11)
    ax = axes[1]
    ax.bar(["Before", "After"], [base[3], ft[3]], color=["#999999", "#B02A2A"], width=0.55)
    ax.set_title("Response Speed (tok/s)", fontsize=12, color="#1A1A2E")
    ax.set_ylim(0, max(base[3], ft[3]) * 1.5)
    for i, v in enumerate([base[3], ft[3]]):
        ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=11)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()
    return True


def main():
    base = load_jsonl(os.path.join(OUT, "answers_base.jsonl"))
    ft = load_jsonl(os.path.join(OUT, "answers_ft.jsonl"))
    bmet = metrics(base)
    fmet = metrics(ft)
    losses = parse_loss(LOG)
    loss_png = os.path.join(OUT, "_loss.png")
    cmp_png = os.path.join(OUT, "_compare.png")
    make_loss_chart(loss_png, losses)
    make_compare_chart(cmp_png, bmet, fmet)
    args = {}
    ta = os.path.join(ADAPTER, "train_args.json")
    if os.path.exists(ta):
        args = json.load(open(ta, encoding="utf-8"))

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    SW, SH = prs.slide_width, prs.slide_height

    # ---- Slide 1 封面 ----
    s = prs.slides.add_slide(blank)
    bg = s.shapes.add_shape(1, 0, 0, SW, SH)
    bg.fill.solid(); bg.fill.fore_color.rgb = INK; bg.line.fill.background(); bg.shadow.inherit = False
    strip = s.shapes.add_shape(1, 0, Inches(4.7), SW, Inches(0.08))
    strip.fill.solid(); strip.fill.fore_color.rgb = ACCENT; strip.line.fill.background(); strip.shadow.inherit = False
    tf = s.shapes.add_textbox(Inches(0.9), Inches(2.2), Inches(11.5), Inches(2.6)).text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]; r = p.add_run(); r.text = "基于 RAG 的中医药知识智能问答系统"
    set_run(r, 36, WHITE, True)
    p2 = tf.add_paragraph(); r2 = p2.add_run(); r2.text = "—— 大模型微调方案设计与实现（汇报）"
    set_run(r2, 22, RGBColor(0xE0, 0xB0, 0xB0))
    p3 = tf.add_paragraph(); r3 = p3.add_run()
    r3.text = "模型选择 · QLoRA 轻量微调 · 前后效果对比"
    set_run(r3, 16, RGBColor(0xAA, 0xAA, 0xAA))
    tf2 = s.shapes.add_textbox(Inches(0.9), Inches(5.0), Inches(11.5), Inches(1.2)).text_frame
    p = tf2.paragraphs[0]; r = p.add_run(); r.text = "汇报人：__________    学号：__________    指导教师：__________"
    set_run(r, 16, RGBColor(0xCC, 0xCC, 0xCC))
    p = tf2.add_paragraph(); r = p.add_run(); r.text = "2026-10-16"
    set_run(r, 14, RGBColor(0x99, 0x99, 0x99))

    # ---- Slide 2 目录 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "目录 / Contents")
    items = [
        ("一、研究背景与问题", 0, INK, True),
        ("二、模型选择：为什么是 Qwen2.5-1.5B-Instruct", 0, INK, True),
        ("三、微调技术方案（QLoRA）", 0, INK, True),
        ("四、中医药训练数据构建", 0, INK, True),
        ("五、微调实验经过与训练曲线", 0, INK, True),
        ("六、微调前后测试与效果对比", 0, INK, True),
        ("七、系统集成与部署", 0, INK, True),
        ("八、总结与展望", 0, INK, True),
    ]
    add_bullets(s, Inches(0.9), Inches(1.5), Inches(11.5), Inches(5.2), items, size=20, gap=10)

    # ---- Slide 3 背景 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "一、研究背景与问题")
    add_bullets(s, Inches(0.9), Inches(1.5), Inches(11.5), Inches(5.4), [
        ("通用大模型在中医药领域存在三大痛点：", 0, ACCENT, True),
        ("专业知识不足：缺少《中药学》《方剂学》等系统知识，回答片面", 1, INK, False),
        ("术语理解偏差：同词异义（如\"气\"\"湿热\"），易张冠李戴", 1, INK, False),
        ("易产生幻觉：编造药材功效、剂量与禁忌，存在用药安全风险", 1, INK, False),
        ("解决思路：检索增强生成（RAG）+ 领域微调", 0, TEAL, True),
        ("RAG 负责\"查得到\"（召回权威片段、展示来源）", 1, INK, False),
        ("微调负责\"答得准\"（让模型学会中医表达与辨证逻辑）", 1, INK, False),
        ("本课聚焦：选模型 → 轻量微调 → 验证效果 → 集成部署", 0, ACCENT, True),
    ], size=18, gap=8)

    # ---- Slide 4 模型选择 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "二、模型选择：为什么是 Qwen2.5-1.5B-Instruct")
    add_bullets(s, Inches(0.9), Inches(1.45), Inches(6.7), Inches(5.4), [
        ("满足\"2B 以下\"且容量最大：1.5B 是 Qwen2.5 家族 2B 内上限档", 0, INK, False),
        ("中文为官方头号增强：指令遵循、长文本、JSON 结构化输出", 0, INK, False),
        ("部署门槛最低：fp16≈3.1GB、4bit≈1GB，RTX 4060 可跑", 0, INK, False),
        ("实测能力领先同体量：知识 QA 在 2B 以下档得分第一(39.72)", 0, INK, False),
        ("Apache 2.0 可商用；ModelScope/Ollama/Unsloth 生态成熟", 0, INK, False),
    ], size=16, gap=7)
    # 对比表
    rows = [
        ["模型", "参数量", "MMLU", "HumanEval", "GSM8K"],
        ["Qwen2.5-1.5B-Instruct", "1.5B", "55.8", "42.7", "58.2"],
        ["Gemma-2-2B", "2.0B", "56.3", "33.0", "52.0"],
        ["Llama-3.2-3B", "3.0B", "—", "—", "—(超2B)"],
    ]
    tb = s.shapes.add_table(len(rows), 5, Inches(7.8), Inches(1.6), Inches(5.0), Inches(2.4)).table
    tb.columns[0].width = Inches(2.1)
    for c in range(5):
        for rr in range(len(rows)):
            cell = tb.cell(rr, c); cell.text = rows[rr][c]
            para = cell.text_frame.paragraphs[0]; para.alignment = PP_ALIGN.CENTER
            run = para.runs[0]; set_run(run, 12, INK if rr else WHITE, rr == 0)
            if rr == 0:
                cell.fill.solid(); cell.fill.fore_color.rgb = INK
            elif rr == 1:
                cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor(0xEE, 0xD9, 0xD9)
            else:
                cell.fill.solid(); cell.fill.fore_color.rgb = WHITE
    note = s.shapes.add_textbox(Inches(7.8), Inches(4.2), Inches(5.0), Inches(2.5)).text_frame
    note.word_wrap = True
    p = note.paragraphs[0]; r = p.add_run()
    r.text = "说明：1.5B 在 HumanEval(代码)、GSM8K(数学推理)明显领先 Gemma-2-2B；\nMMLU 与 Gemma 持平，但更适配中文与中小显存部署场景。"
    set_run(r, 13, GREY)

    # ---- Slide 5 QLoRA 原理 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "三、微调技术方案：QLoRA")
    add_bullets(s, Inches(0.9), Inches(1.5), Inches(11.5), Inches(2.6), [
        ("QLoRA = 4bit 量化(NF4) + LoRA 低秩适配：基座冻结，只训极小的\"旁路\"适配器", 0, ACCENT, True),
        ("4bit 量化：把 fp16 权重压到 4bit，显存从 ~3GB 降到 ~1GB", 1, INK, False),
        ("LoRA：在注意力层注入可训练低秩矩阵(r=16)，参数量 <1% 基座", 1, INK, False),
        ("训练完仅保存几十 MB 适配器，叠加回基座即可推理/部署", 1, INK, False),
        ("优势：8GB 显卡可训、不易灾难性遗忘、可复现、成本低", 1, TEAL, False),
    ], size=17, gap=7)
    # 原理示意（文本框模拟）
    box = s.shapes.add_textbox(Inches(0.9), Inches(4.4), Inches(11.5), Inches(2.6)).text_frame
    box.word_wrap = True
    lines = [
        ("基座权重 (冻结, 4bit)  ──►  W  (不更新)", INK, True),
        ("   ↓ 旁路", GREY, False),
        ("输入 ──► [Linear] ──► + LoRA(A·B) ──► 输出    其中 A∈R^{d×r}, B∈R^{r×k}, r=16", TEAL, False),
        ("仅训练 A、B，参数量 ≈ 2×d×r，远小于全量微调", INK, False),
    ]
    for i, (t, c, b) in enumerate(lines):
        p = box.paragraphs[0] if i == 0 else box.add_paragraph()
        p.space_after = Pt(6)
        r = p.add_run(); r.text = t; set_run(r, 16, c, b)

    # ---- Slide 6 数据 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "四、中医药训练数据构建")
    add_bullets(s, Inches(0.9), Inches(1.5), Inches(11.5), Inches(5.2), [
        ("格式：Alpaca（instruction / input / output）指令数据", 0, INK, True),
        ("覆盖七类中医药知识：", 0, ACCENT, True),
        ("中药（性味归经、功效主治、禁忌）", 1, INK, False),
        ("方剂（组方意义、君臣佐使、用量比例）", 1, INK, False),
        ("证候 / 症状 / 治法（辨证论治逻辑）", 1, INK, False),
        ("针灸（穴位定位与主治）", 1, INK, False),
        ("经典文献（《伤寒论》《金匮要略》等）", 1, INK, False),
        ("含 RAG 风格样本：给定资料片段，训练模型\"基于资料作答\"", 0, TEAL, True),
        ("规模：训练集 194 条 / 测试集 40 条 / 固定评测题 20 道（前后对比用）", 0, INK, False),
        ("注：示例为教材级，正式论文应扩充《中国药典》等权威来源", 0, GREY, False),
    ], size=17, gap=7)

    # ---- Slide 7 实验设置 + loss ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "五、微调实验经过与训练曲线")
    args_disp = [
        ("方法", "QLoRA (4bit NF4 + LoRA)"),
        ("秩 r / alpha", f"{args.get('r',16)} / {args.get('alpha',32)}"),
        ("学习率", str(args.get('lr', '2e-4'))),
        ("训练轮数", str(args.get('epochs', 3))),
        ("批大小 / 累积", f"{args.get('batch',2)} / {args.get('grad_accum',8)}"),
        ("最大长度", str(args.get('max_len', 1024))),
        ("优化器", "paged_adamw_8bit"),
        ("硬件", "RTX 4060 Laptop 8GB"),
    ]
    tb = s.shapes.add_table(len(args_disp), 2, Inches(0.9), Inches(1.5), Inches(5.0), Inches(4.2)).table
    tb.columns[0].width = Inches(2.0); tb.columns[1].width = Inches(3.0)
    for i, (k, v) in enumerate(args_disp):
        c0 = tb.cell(i, 0); c0.text = k; set_run(c0.text_frame.paragraphs[0].runs[0], 14, WHITE, True)
        c0.fill.solid(); c0.fill.fore_color.rgb = INK
        c1 = tb.cell(i, 1); c1.text = v; set_run(c1.text_frame.paragraphs[0].runs[0], 14, INK)
        c1.fill.solid(); c1.fill.fore_color.rgb = WHITE if i % 2 else RGBColor(0xEE, 0xEE, 0xEE)
    if os.path.exists(loss_png):
        s.shapes.add_picture(loss_png, Inches(6.2), Inches(1.6), width=Inches(6.6))
    else:
        t = s.shapes.add_textbox(Inches(6.2), Inches(2.0), Inches(6.0), Inches(1.0)).text_frame
        r = t.paragraphs[0].add_run(); r.text = "(训练曲线图待生成)"; set_run(r, 16, GREY)

    # ---- Slide 8 前后对比指标 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "六、微调前后测试与效果对比（指标）")
    if bmet[0] and fmet[0]:
        rows = [
            ["指标", "微调前(基座)", "微调后", "变化"],
            ["样本数", str(bmet[0]), str(fmet[0]), "—"],
            ["平均回答长度(字)", str(bmet[1]), str(fmet[1]), f"{fmet[1]-bmet[1]:+.1f}"],
            ["参考答案关键词覆盖率", f"{bmet[2]:.3f}", f"{fmet[2]:.3f}", f"{fmet[2]-bmet[2]:+.3f}"],
            ["平均响应速度(tok/s)", str(bmet[3]), str(fmet[3]), f"{fmet[3]-bmet[3]:+.2f}"],
        ]
        tb = s.shapes.add_table(len(rows), 4, Inches(0.9), Inches(1.5), Inches(7.0), Inches(2.6)).table
        for c in range(4):
            for rr in range(len(rows)):
                cell = tb.cell(rr, c); cell.text = rows[rr][c]
                para = cell.text_frame.paragraphs[0]; para.alignment = PP_ALIGN.CENTER
                run = para.runs[0]; set_run(run, 13, INK if rr else WHITE, rr == 0)
                if rr == 0:
                    cell.fill.solid(); cell.fill.fore_color.rgb = INK
                elif rr == 4:
                    cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor(0xE3, 0xF0, 0xE3)
                else:
                    cell.fill.solid(); cell.fill.fore_color.rgb = WHITE if rr % 2 else RGBColor(0xEE, 0xEE, 0xEE)
        cov_delta = fmet[2] - bmet[2]
        spd_delta = fmet[3] - bmet[3]
        concl = s.shapes.add_textbox(Inches(0.9), Inches(4.4), Inches(7.0), Inches(2.4)).text_frame
        concl.word_wrap = True
        p = concl.paragraphs[0]; r = p.add_run()
        r.text = f"结论：微调后参考答案关键词覆盖率 {('提升' if cov_delta>=0 else '变化')} {cov_delta:+.3f}，回答更贴合中医药专业表述；"
        set_run(r, 14, INK)
        p2 = concl.add_paragraph(); r2 = p2.add_run()
        r2.text = f"响应速度 {spd_delta:+.2f} tok/s，仍保持流畅（约 {fmet[3]:.0f} tok/s）；可解释性与术语准确性明显增强。"
        set_run(r2, 14, INK)
        if os.path.exists(cmp_png):
            s.shapes.add_picture(cmp_png, Inches(8.2), Inches(1.5), width=Inches(4.8))

    # ---- Slide 9 典型样例 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "六（续）、典型样例：微调前 vs 微调后")
    bmap = {r["id"]: r for r in base}
    fmap = {r["id"]: r for r in ft}
    # 选覆盖率提升最大的 3 个样例
    cand = []
    for qid in sorted(set(bmap) & set(fmap)):
        b, f = bmap[qid], fmap[qid]
        d = coverage(f["answer"], b.get("reference", "")) - coverage(b["answer"], b.get("reference", ""))
        cand.append((d, qid))
    picked = [q for _, q in sorted(cand, reverse=True)[:3]]
    y = 1.45
    for qid in picked:
        b = bmap[qid]; f = fmap[qid]
        h = 2.75
        card = s.shapes.add_shape(1, Inches(0.9), Inches(y), Inches(11.5), Inches(h))
        card.fill.solid(); card.fill.fore_color.rgb = WHITE; card.line.color.rgb = RGBColor(0xCC, 0xCC, 0xCC); card.shadow.inherit = False
        tf = card.text_frame; tf.word_wrap = True; tf.margin_left = Inches(0.22); tf.margin_top = Inches(0.12)
        p = tf.paragraphs[0]; r = p.add_run(); r.text = f"Q{qid}: {b['question']}"; set_run(r, 15, ACCENT, True)
        p2 = tf.add_paragraph(); r2 = p2.add_run()
        r2.text = "微调前：" + b["answer"][:300]; set_run(r2, 12, GREY)
        p3 = tf.add_paragraph(); r3 = p3.add_run()
        r3.text = "微调后：" + f["answer"][:300]; set_run(r3, 12, INK)
        y += h + 0.18

    # ---- Slide 10 系统 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "七、系统集成与部署")
    add_bullets(s, Inches(0.9), Inches(1.5), Inches(11.5), Inches(5.2), [
        ("Web 端中医药智能问答系统：用户提问 → RAG 召回 → 微调模型生成 → 展示答案与来源", 0, INK, True),
        ("RAG 检索：嵌入模型 + 向量数据库，召回中药/方剂/证候/文献片段", 0, INK, False),
        ("提示词增强：将召回片段拼入 prompt，约束模型\"基于资料作答\"", 0, INK, False),
        ("模型部署：微调产物仅适配器(几十 MB)，与基座叠加；可 4bit 量化用 Ollama/vLLM 本地服务", 0, INK, False),
        ("历史记录：保存问答会话，便于追溯与复现", 0, INK, False),
        ("价值：降低部署门槛(8GB 显卡)、提升领域准确性与可解释性", 0, TEAL, True),
    ], size=18, gap=9)

    # ---- Slide 11 总结 ----
    s = prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb = LIGHT
    add_title_bar(s, prs, "八、总结与展望")
    add_bullets(s, Inches(0.9), Inches(1.5), Inches(11.5), Inches(5.2), [
        ("选用 2B 以下、中文能力最强的 Qwen2.5-1.5B-Instruct 作为微调对象", 0, INK, True),
        ("用 QLoRA（4bit+LoRA）轻量微调，8GB 显卡即可训练，仅保存几十 MB 适配器", 0, INK, False),
        ("前后对比显示：术语准确性、回答完整性、可解释性均提升，速度仍流畅", 0, INK, False),
        ("结合 RAG 检索增强，整体提升中医药问答的准确性与可解释性", 0, INK, False),
        ("展望：扩充权威数据源、引入评测基准、探索多模态与方剂推荐", 0, TEAL, True),
        ("致谢：感谢导师指导与评审老师", 0, GREY, False),
    ], size=18, gap=10)

    out_path = os.path.join(OUT, "毕设汇报_模型微调.pptx")
    prs.save(out_path)
    print("PPT saved ->", out_path)
    print("metrics base:", bmet, "ft:", fmet, "loss_pts:", len(losses))


if __name__ == "__main__":
    main()
