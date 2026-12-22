# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/web_demo.py
# 作用：RAG 网页问答界面（R2 生成器 + bge 实时检索），与评测管线口径一致
# 运行（在 Windows 终端敲，不要在这里敲）：
#   D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/web_demo.py
# 运行后终端会打印一个地址（默认 http://127.0.0.1:7860），用浏览器打开即可对话。
#
# 2026-11-25 更新：生成器由旧 R0 适配器切换为 R2（高依据数据增强，推荐模型）；
#                  新增实时检索注入【参考资料】，保证与 R2 训练/评测格式对齐。
# 2026-12-19 更新：生成器切换为论文终版 exp50/ep003（全量 358 题评测的最优轮次），
#                  与论文数据口径一致；旧 R2 在「人参的功效」上逐句溯源仅 1/5，
#                  ep003 为 5/5，差异来自模型答案格式而非知识库数据缺失。
# 2026-11-30 更新①：补齐历史记录查询功能——SQLite 持久化，支持关键词/日期检索与清空。
# 2026-11-30 更新②：界面升级为学术风格三标签布局——问答卡片 + 来源卡片 +
#                  侧边栏系统说明 + 历史统计表格 + 系统说明页；检索/生成后端不变。
# 2026-12-13 更新③：新增「推理依据层」——句级溯源、证候鉴别并列、配伍禁忌拦截。
#                  生成链路不变，只在答案之外加一层确定性核验，不引入新的幻觉。
import os, sys, html, re
import numpy as np
import pandas as pd
import torch
from transformers import (
    AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
    AutoModel, AutoModelForSequenceClassification,
)
from peft import PeftModel
import gradio as gr

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import eval_lib as E
import chat_history as H
import reason_layer as RL
import triage_layer as TL   # 2026-12-14：分诊层（红旗征→等级，纯规则，不依赖检索）

# ---------- 路径配置 ----------
MODEL_DIR   = os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct")
ADAPTER     = os.path.join(BASE, "outputs", "exp50", "adapters", "ep003")  # 论文终版：全量358题最优轮次
EMB_MODEL   = os.path.join(BASE, "models", "bge-base-zh-v1.5")
RERANK_MODEL= os.path.join(BASE, "models", "bge-reranker-v2-m3")
IDX         = os.path.join(BASE, "outputs", "index")
TOPK        = 5                                                         # 与评测口径一致：top5
# 与训练/评测完全相同的系统提示词（exp_ab_week.SYS_BASE）
SYS = ("你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，"
       "资料中没有的内容不要编造；引用时注明出处。")

print("正在加载数据与模型（首次加载约 1~2 分钟）...", flush=True)

# ---------- ① 知识库与向量索引 ----------
chunks = E.read_jsonl(os.path.join(BASE, "data", "kb_chunks.jsonl"))
emb = np.load(os.path.join(IDX, "bge_chunks_emb.npy")).astype(np.float32)
EMB_MAT = torch.from_numpy(emb).cuda()          # [68868, 768]，常驻显存约 210MB
print(f"知识库 {len(chunks)} 块，向量矩阵 {tuple(EMB_MAT.shape)}", flush=True)

# ---------- ② 生成器：4bit 基座 + R2 LoRA 适配器 ----------
bnb = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)
base = AutoModelForCausalLM.from_pretrained(
    MODEL_DIR, quantization_config=bnb, device_map="auto", trust_remote_code=True
)
model = PeftModel.from_pretrained(base, ADAPTER, device_map="auto")
model.eval()
tok = AutoTokenizer.from_pretrained(MODEL_DIR, trust_remote_code=True)
print("生成器加载完成（exp50/ep003 终版适配器）", flush=True)

# ---------- ③ 检索编码器（bge-base-zh）----------
etok = AutoTokenizer.from_pretrained(EMB_MODEL, trust_remote_code=True)
emodel = AutoModel.from_pretrained(EMB_MODEL, dtype=torch.float16,
                                   trust_remote_code=True).cuda().eval()

# ---------- ④ 重排器（bge-reranker-v2-m3，与评测同款）----------
rtok = AutoTokenizer.from_pretrained(RERANK_MODEL, trust_remote_code=True)
rr = AutoModelForSequenceClassification.from_pretrained(
    RERANK_MODEL, dtype=torch.float16, trust_remote_code=True).cuda().eval()
print("检索/重排模型加载完成", flush=True)

# ---------- ⑤ 推理依据层（纯规则，不占显存）----------
RLAYER = RL.ReasonLayer()
TRIAGE = TL.TriageLayer()   # 分诊层规则表 data/triage_rules.json
print(f"推理依据层就绪：证型条目 {len(RLAYER.entries)} 条，"
      f"禁忌规则 {len(RLAYER.contra)} 组（展开 {RLAYER.n_pairs()} 个药对）", flush=True)


def retrieve(question, cand=10):
    """向量检索 top-cand → reranker 精排 → reverse 打包。
    返回 (参考资料文本, 来源字符串, 命中的知识块列表)，供来源卡片化展示。"""
    q = "为这个句子生成表示以用于检索相关文章：" + question
    enc = etok(q, padding=True, truncation=True, max_length=512,
               return_tensors="pt").to("cuda")
    with torch.no_grad():
        h = emodel(**enc).last_hidden_state[:, 0]
        h = torch.nn.functional.normalize(h, dim=-1).float()
        sims = (h @ EMB_MAT.T)[0]
        idx = torch.topk(sims, k=cand).indices.tolist()

    pairs = [(question, chunks[i]["text"]) for i in idx]
    renc = rtok([p[0] for p in pairs], [p[1] for p in pairs],
                padding=True, truncation=True, max_length=512,
                return_tensors="pt").to("cuda")
    with torch.no_grad():
        scores = rr(**renc).logits.view(-1).float().cpu().tolist()

    ranked = sorted(zip(scores, idx), key=lambda x: -x[0])[:TOPK]
    ranked = list(reversed(ranked))             # 最相关放最后、离问题最近
    picked = [chunks[i] for _, i in ranked]
    context = "\n\n".join(
        f"【{c['source']}·{c['title'][:24]}】{c['text']}" for c in picked
    )
    sources = "；".join(f"{c['source']}·{c['title'][:16]}" for c in reversed(picked))
    return context, sources, picked


def answer(question, state=None):
    """检索 → 生成答案 → 推理依据层核验 → 写历史库 → 来源卡片 + 依据面板。
    返回 (答案正文, 来源卡片 HTML, 推理依据 HTML, 会话状态)。"""
    context, sources, picked = retrieve(question)
    user = f"【参考资料】\n{context}\n\n【问题】{question}"
    msgs = [{"role": "system", "content": SYS}, {"role": "user", "content": user}]
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    inp = tok(text, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(
            **inp, max_new_tokens=384, do_sample=False, repetition_penalty=1.1
        )
    ans = tok.decode(out[0][inp["input_ids"].shape[1]:], skip_special_tokens=True)
    try:
        H.add_record(question, ans, sources)
    except Exception as exc:
        print("历史记录写入失败：", exc, flush=True)

    # 推理依据层：三件事都在这里做，全部可指回 chunk_id
    trace = RLAYER.trace(ans, picked, thresh=0.30)
    diff = RLAYER.differentiate(question)
    if state is not None:
        diff["candidates"] = state.observe(diff["candidates"])
    warn = RLAYER.scan_contra(question + " " + ans)
    mention = RLAYER.mentions(picked, question=question)
    # 分诊卡片放在依据面板最前面：先告诉用户"现在该做什么"，再讲辨证
    panel = TRIAGE.render(question) + build_reason_panel(trace, diff, warn, mention, picked)
    return ans, build_source_cards(picked), panel, state


# ---------------- 界面：学术风格三标签布局 ----------------

TOP_BANNER = """
<div id="tc-banner">
  <div class="tc-banner-text">
    <h1>中医药智能问答系统</h1>
    <p>检索增强生成 · Qwen2.5-1.5B + 领域微调（终版 ep003） · 证据可溯源</p>
  </div>
  <div class="tc-badges">
    <span class="tc-badge">ep003 终版生成器</span>
    <span class="tc-badge">bge 检索 + 重排</span>
    <span class="tc-badge">top5 证据</span>
  </div>
</div>
"""

SIDE_BAR = """
<div id="tc-sidebar">
  <div class="tc-card">
    <h3>系统说明</h3>
    <p>答案严格依据本地知识库生成。每次提问会实时检索相关片段，经神经重排后取前 5 条作为证据，再交由领域微调模型组织答案。</p>
    <p>下方「参考依据」卡片列出本次生成实际使用的知识块，可逐条核对。</p>
  </div>
  <div class="tc-card tc-warn">
    <h3>使用边界</h3>
    <p>本系统仅供学习与知识辅助，<strong>不作为医疗诊断依据</strong>。涉及用药与诊疗请咨询专业医师。</p>
  </div>
  <div class="tc-card tc-meta">
    <h3>技术口径</h3>
    <p>知识库 68,868 块 · 术语表 9,494 条<br>
       基座 Qwen2.5-1.5B-Instruct · 4bit + LoRA<br>
       贪心解码 · max_new_tokens=384</p>
  </div>
</div>
"""

SOURCE_PLACEHOLDER = """
<div id="tc-source">
  <div class="src-title">参考依据</div>
  <div class="src-empty">提问后，这里会展示本次生成所依据的知识片段。</div>
</div>
"""


_CIRCLED = {1: "①", 2: "②", 3: "③", 4: "④", 5: "⑤",
            6: "⑥", 7: "⑦", 8: "⑧", 9: "⑨", 10: "⑩"}


def clean_source_text(s):
    """只清洗「展示」：去掉 LaTeX 残留、PUA 乱码符与 PDF 抽取造成的重复片段。
    注意：不改检索、不改送进模型的 context、不改溯源判定，论文数据口径不受影响。"""
    s = s or ""
    s = s.replace("\uf0f3", "·").replace("\uf0b7", "·")
    s = re.sub(r"[\ue000-\uf8ff]", "", s)                       # 私用区乱码符
    s = re.sub(r"\$?\\textcircled\{(\d+)\}\$?",
               lambda m: _CIRCLED.get(int(m.group(1)), m.group(1)), s)
    s = s.replace("$", "")                                      # 公式定界符
    for a, b in (("\\sim", "~"), ("\\%", "%"), ("\\&", "&"), ("\\_", "_"),
                 ("\\times", "×"), ("\\cdot", "·"), ("\\leq", "≤"),
                 ("\\geq", "≥"), ("\\pm", "±"), ("\\alpha", "α"), ("\\beta", "β")):
        s = s.replace(a, b)
    s = re.sub(r"\\(?:mathrm|mathbf|text|mathbb)\s*\{?\s*([^{}]*?)\s*\}?", r"\1", s)
    s = re.sub(r"\\(?:left|right|displaystyle|quad)", "", s)
    s = re.sub(r"\^\{?([^{}]{1,6})\}?", r"^\1", s)
    s = re.sub(r"_\{?([^{}]{1,6})\}?", r"_\1", s)
    s = re.sub(r"[{}]", "", s)                                  # 残留成对/孤立花括号
    # 中文之间的空格去掉，英文/数字间保留
    s = re.sub(r"(?<=[\u4e00-\u9fa5，。、；：（）「」])\s+"
               r"(?=[\u4e00-\u9fa5，。、；：（）「」])", "", s)
    for _ in range(4):                                          # PDF 逐字稿重复片段
        prev = s
        s = re.sub(r"(.{4,40}?)\1{1,}", r"\1", s)
        if s == prev:
            break
    s = re.sub(r"\s*([，。、；：])", r"\1", s)
    s = re.sub(r"([，。、；：])\1+", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def build_source_cards(picked):
    """把命中的知识块渲染成可核对的来源卡片，文本清洗后全部转义。"""
    if not picked:
        return SOURCE_PLACEHOLDER
    cards = []
    # picked 按倒序打包（最相关在最后），展示时反过来，让读者先看最相关证据
    for i, c in enumerate(reversed(picked), 1):
        src = html.escape(str(c.get("source", "未知来源")))
        title = html.escape(str(c.get("title", "无标题")))
        text = html.escape(clean_source_text(str(c.get("text", "")))[:150])
        cards.append(
            '<div class="src-card">'
            f'<div class="src-head"><span class="src-no">{i}</span>'
            f'<span class="src-title-text">{title}</span>'
            f'<span class="src-tag">{src}</span></div>'
            f'<p class="src-text">{text}…</p></div>'
        )
    return ('<div id="tc-source"><div class="src-title">参考依据 · top'
            f'{len(cards)}</div>{"".join(cards)}</div>')


REASON_PLACEHOLDER = """
<div id="tc-reason">
  <div class="src-title">推理依据</div>
  <div class="src-empty">提问后，这里会显示：这句结论出自哪块原文、可能对应哪几种证候、以及是否命中配伍禁忌。</div>
</div>
"""


def _chips(label, items, cls=""):
    if not items:
        return ""
    body = "".join(f'<span class="rx-chip">{html.escape(str(x))}</span>' for x in items)
    return f'<div class="rx-row {cls}"><span class="rx-lab">{label}</span>{body}</div>'


def build_reason_panel(trace, diff, warnings, mentions, picked):
    """把溯源、鉴别、禁忌三块拼成一张面板。所有文本转义，块号与「参考依据」卡片一致。"""
    out = ['<div id="tc-reason"><div class="src-title">推理依据'
           '<span class="rx-title-note">规则核验 · 不参与生成 · 可逐条指回原文</span></div>']

    # ① 配伍禁忌：最要紧，放最上面
    if warnings:
        rows = []
        for w in warnings:
            exc = (f'<div class="rx-small">例外：{html.escape(w["exception"])}</div>'
                   if w.get("exception") else "")
            rows.append(
                '<div class="rx-warn-row">'
                f'<b>{html.escape("、".join(w["a"]))} × {html.escape("、".join(w["b"]))}</b>'
                f'<span class="rx-tag">{html.escape(w["type"])}·{html.escape(w["severity"])}</span>'
                f'<div class="rx-small">{html.escape(w["text"])}'
                f'（出处 {html.escape(w["chunk_id"])}）</div>{exc}</div>')
        out.append('<div class="rx-card rx-danger"><div class="rx-h">配伍禁忌提示</div>'
                   + "".join(rows)
                   + '<div class="rx-small">命中传统「十八反/十九畏」，用药请交由医师判断。</div></div>')

    # ② 证候鉴别：并列候选，不做唯一结论
    cands = diff.get("candidates") or []
    if cands:
        out.append('<div class="rx-sub">可能对应的证候方向'
                   '<span class="rx-hint">并列候选 · 不是诊断结论</span></div>')
        out.append(f'<div class="rx-note">在 {diff.get("n_pool", 0)} 条结构化证型条目中，'
                   f'按「命中的主症/舌脉条数」排序，取前 {len(cands)} 条并列。'
                   f'支持度 = 命中证据占该证型全部证据的比例。</div>')
        for i, c in enumerate(cands, 1):
            pct = int(round(c["support"] * 100))
            out.append(
                '<div class="rx-item">'
                f'<div class="rx-line"><span class="rx-rank">{i}</span>'
                f'<b>{html.escape(c["name"])}</b>'
                f'<span class="rx-pill">证据支持度 {pct}%</span>'
                f'<span class="rx-cid">{html.escape(c["chunk_id"])}</span></div>'
                f'<div class="rx-bar"><i style="width:{pct}%"></i></div>'
                + _chips("命中主症", c["hit_main"], "rx-hit")
                + _chips("命中舌脉", c["hit_tp"], "rx-hit")
                + _chips("反证", c.get("anti", []), "rx-anti")
                + _chips("尚缺主症", c["missing_main"], "rx-miss")
                + _chips("需确认", c["missing_tp"], "rx-miss")
                + (f'<div class="rx-row"><span class="rx-lab">常见于</span>'
                   f'<span class="rx-dis">{html.escape("、".join(c["diseases"]))}</span></div>'
                   if c.get("diseases") else "")
                + (f'<div class="rx-small">{html.escape(c.get("flag", ""))}</div>'
                   if c.get("flag") else "")
                + f'<div class="rx-small">原文：{html.escape(c["title"][:26])}</div>'
                '</div>')
        if diff.get("deferred"):
            names = "、".join(d["name"] for d in diff["deferred"])
            out.append('<div class="rx-card rx-guard"><div class="rx-h">未纳入的重证假设</div>'
                       f'<div class="rx-small">{html.escape(names)} 等属重证/危证，'
                       '按规则需「≥2 条主症且有舌脉支持」才列为候选，本轮证据不足，故不展示为'
                       '可能结论，也不随追问自动升级。</div></div>')
        if diff.get("note"):
            out.append(f'<div class="rx-note rx-warn2">{html.escape(diff["note"])}</div>')

    # ②b 证型表没覆盖时，退回「原文里提到的证型/病名」
    if not cands and mentions:
        out.append('<div class="rx-sub">原文提到的相关证型/病名'
                   '<span class="rx-hint">来自本次检索到的原文</span></div>')
        items = "".join(
            f'<span class="rx-chip rx-chip2">{html.escape(m["name"])}'
            f'（{html.escape(m["kind"])}·第{m["chunk"] + 1}块）</span>'
            for m in mentions)
        out.append(f'<div class="rx-row">{items}</div>')
        out.append('<div class="rx-note">该主题未落在结构化证型表的覆盖范围内，'
                   '这里只列出原文中出现过的名称，不作为结论。</div>')
    elif not cands:
        out.append('<div class="rx-sub">证候鉴别</div>')
        out.append('<div class="rx-note">未在证型表中找到与描述足够吻合的条目。'
                   '这通常意味着：描述过短、缺少舌象脉象，或该主题不在 283 条证型覆盖范围内。'
                   '系统不会在这种情况下硬给结论。</div>')

    # ③ 句级溯源
    s = trace["stats"]
    out.append('<div class="rx-sub">答案逐句溯源'
               f'<span class="rx-hint">{s["n_supported"]}/{s["n_claim"]} 句可指回原文</span></div>')
    if s["n_claim"] == 0:
        out.append('<div class="rx-note">本答案没有可核验的断言句。</div>')
    else:
        marks = "①②③④⑤⑥⑦⑧⑨⑩"
        for i, r in enumerate(trace["sentences"]):
            mark = marks[i] if i < len(marks) else f"({i + 1})"
            txt = html.escape(r["text"][:70]) + ("…" if len(r["text"]) > 70 else "")
            if r["supported"]:
                src = f'第 {len(picked) - r["chunk"]} 块 · 覆盖 {int(r["score"] * 100)}%'
                cls = "rx-sent"
            else:
                src = "无原文支撑"
                cls = "rx-sent rx-unsup"
            out.append(f'<div class="{cls}"><span class="rx-no">{mark}</span>'
                       f'<span class="rx-stext">{txt}</span>'
                       f'<span class="rx-src">{src}</span></div>')
        if s["n_unsupported"]:
            out.append('<div class="rx-note">标红句在本次 top5 证据中找不到对应原文，'
                       '可能是模型凭参数记忆补的，建议以参考依据卡片为准。</div>')
            if s["n_unsupported"] == s["n_claim"]:
                out.append('<div class="rx-note rx-warn2">本轮全部断言句都未命中原文：'
                           '这类泛化的就医/生活建议（休息、保暖、就医等）本就不在中医药知识块的'
                           '收录范围内，属知识库覆盖边界，不是数据缺失。'
                           '如需可溯源的回答，请改问具体方剂、药材、证型或经典条文。</div>')

    out.append("</div>")
    return "".join(out)


ABOUT_MD = """
## 系统概述

本系统面向中医药知识查询与学习辅助场景，采用「数据层—检索层—生成层—核验层—交互层」五层架构。
在线链路为：用户提问 → bge 向量召回 → 神经重排 → top5 证据打包 → 领域微调模型生成
→ **推理依据层核验（句级溯源 / 证候鉴别 / 配伍禁忌）** → 来源标注 → 历史入库。

## 推理依据层做什么

生成模型本身不解释自己「凭什么」，因此答案之外再加一层确定性核验，全部规则化、不调用模型：

1. **句级溯源**：把答案拆成断言句，逐句在 top5 证据里找覆盖度最高的一块，标出块号与覆盖率；
   找不到的句子直接标红，提示「无原文支撑」。
2. **证候鉴别**：从知识库的教材原文中抽出 283 条「证名—主症—次症—舌脉—常见病—出处」条目，
   按用户描述比对，并列给出 2–4 个候选，并列出命中了哪些主症、还缺哪条舌脉、原文在哪一块。
3. **配伍禁忌拦截**：依据知识库原文整理十八反、十九畏共 12 组规则（展开 289 个药对），
   问题或答案中出现反药同用即提示，并注明出处与经典例外（如海藻玉壶汤）。

## 为什么不会「越问越像重症」

- 候选始终并列，不输出唯一结论；支持度是「证据占该证型全部证据的比例」，不是患病概率。
- 重证/危证（亡阳、中风、厥脱、毒、疫等）必须满足「≥2 条主症 + ≥1 条舌脉」才进入候选，
  否则放入「未纳入的重证假设」，只说明为什么不够。
- 多轮追问时，若本轮没有新增主症或舌脉证据，支持度不允许因追问而抬高。


本系统面向中医药知识查询与学习辅助场景，采用「数据层—检索层—生成层—评测层—交互层」五层架构。
在线链路为：用户提问 → bge 向量召回 → 神经重排 → top5 证据打包 → 领域微调模型生成 → 来源标注 → 历史入库。

## 模块分工

- **微调**：提升领域术语覆盖率，使答案「答得全」。
- **检索增强**：降低幻觉密度，使答案「答得真」。
- 四组对照实验表明，二者作用互补而不可相互替代。

## 评测口径

评测集 358 题，固定 seed=20261110；生成采用贪心解码、max_new_tokens=256。
显著性检验采用配对 bootstrap（B=10000，95% 置信区间）与 Wilcoxon 符号秩检验。

## 已知边界

- 术语覆盖受 top5 上下文信息量限制，理论上限约 0.46。
- 幻觉与覆盖率采用领域术语表确定性判定，属代理指标。
- 历史记录为本地单用户存储，检索方式为字符串匹配。
- 系统不具备临床诊断能力。

## 主要文献依据

Lewis 等提出 RAG 范式[13]；QLoRA 使 8GB 显存微调可行[14]；
DFGLM-TCM 提出检索与微调的分工思想[16]；RGB 基准提供噪声鲁棒性等评测维度[18]。
"""


def submit_question(question, chat, state):
    """问答页提交：生答案、追加对话、清空输入框、刷新来源卡片与推理依据面板。"""
    question = (question or "").strip()
    if not question:
        return chat or [], "", SOURCE_PLACEHOLDER, REASON_PLACEHOLDER, state
    ans, src_html, reason_html, state = answer(question, state)
    new_chat = (chat or []) + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": ans},
    ]
    return new_chat, "", src_html, reason_html, state


def reset_chat():
    return [], "", SOURCE_PLACEHOLDER, REASON_PLACEHOLDER, RL.ConsultState()


def history_stats():
    total = H.count_records()
    today = H.query_history(start_date=pd.Timestamp.now().strftime("%Y-%m-%d"),
                            end_date=pd.Timestamp.now().strftime("%Y-%m-%d"), limit=10000)
    return (f'<div class="tc-card"><h3>历史概况</h3>'
            f'<p>累计 <strong>{total}</strong> 条问答记录 · 今日 <strong>{len(today)}</strong> 条</p>'
            f'<p class="tc-muted">数据库：{html.escape(H.DB_PATH)}</p></div>')


def records_to_df(records):
    rows = []
    for r in records:
        ans = r["answer"].replace("\n", " ")
        rows.append([r["created_at"], r["question"],
                     ans[:120] + ("…" if len(ans) > 120 else ""),
                     r["sources"] or "—"])
    return pd.DataFrame(rows, columns=["时间", "问题", "答案摘要", "参考来源"])


def do_search(keyword, start_date, end_date):
    recs = H.query_history(keyword or "", start_date or "", end_date or "", limit=50)
    return history_stats(), records_to_df(recs), f"共匹配 {len(recs)} 条记录（最多显示 50 条）。"


def do_recent():
    recs = H.query_history(limit=20)
    return history_stats(), records_to_df(recs), f"显示最近 {len(recs)} 条记录。"


def do_clear():
    n = H.clear_history()
    return history_stats(), records_to_df([]), f"已清空 {n} 条历史记录。"


def do_export():
    recs = H.query_history(limit=10000)
    path = os.path.join(BASE, "outputs", "history", "历史记录导出.csv")
    records_to_df(recs).to_csv(path, index=False, encoding="utf-8-sig")
    return path


CSS = """
:root { --tc-ink:#1b2a3a; --tc-green:#1e4e79; --tc-green2:#3d75a8;
        --tc-gold:#b8863f; --tc-bg:#f4f7fa; --tc-card:#ffffff; --tc-line:#e1e8ef;
        --tc-muted:#63758a; }
body { background: var(--tc-bg) !important; color: var(--tc-ink) !important; }
/* 横幅改为浅蓝底 + 深蓝字：深蓝底白字在投影/截图下字发虚，浅底对比更清楚 */
#tc-banner { background: linear-gradient(120deg, #e8f1fa 0%, #d6e8f7 100%);
  border: 1px solid #c3daf0; border-radius: 14px; padding: 22px 28px;
  color: #173a5e; margin-bottom: 16px;
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;
  box-shadow: 0 4px 16px rgba(30,78,121,.10); }
.tc-banner-text h1 { font-size: 24px; font-weight: 700; margin: 0 0 6px; letter-spacing: 1px;
  color: #173a5e; }
.tc-banner-text p { margin: 0; font-size: 13px; color: #31577c; }
.tc-badges { display: flex; gap: 8px; flex-wrap: wrap; }
.tc-badge { border: 1px solid #a9c9e6; border-radius: 999px;
  padding: 5px 12px; font-size: 12px; color: #24547f; background: rgba(255,255,255,.66); }
#tc-sidebar .tc-card, .tc-card { background: var(--tc-card); border: 1px solid var(--tc-line);
  border-radius: 10px; padding: 14px 16px; margin-bottom: 12px;
  box-shadow: 0 2px 10px rgba(30,78,121,.06); }
.tc-card h3 { color: var(--tc-green); font-size: 14px; margin: 0 0 8px; font-weight: 700; }
.tc-card p { font-size: 12.5px; line-height: 1.7; margin: 0 0 6px; }
.tc-warn { border-left: 3px solid var(--tc-gold) !important; background: #fffcf5 !important; }
.tc-meta { font-size: 12px; }
.tc-muted { color: var(--tc-muted); font-size: 11px !important; }
#tc-source { background: var(--tc-card); border: 1px solid var(--tc-line); border-radius: 10px;
  padding: 14px 16px; box-shadow: 0 2px 10px rgba(30,78,121,.06); }
#tc-source .src-title { color: var(--tc-green); font-weight: 700; font-size: 14px;
  padding-bottom: 8px; border-bottom: 2px solid var(--tc-green); margin-bottom: 10px; }
#tc-source .src-empty { color: var(--tc-muted); font-size: 12.5px; }
.src-card { background: #fafcff; border: 1px solid var(--tc-line); border-left: 3px solid var(--tc-green2);
  border-radius: 8px; padding: 10px 12px; margin-bottom: 8px; }
.src-head { display: flex; align-items: center; gap: 8px; margin-bottom: 5px; flex-wrap: wrap; }
.src-no { background: var(--tc-green); color: #fff; border-radius: 50%;
  width: 20px; height: 20px; display: inline-flex; align-items: center; justify-content: center;
  font-size: 11px; flex: none; }
.src-title-text { font-weight: 600; font-size: 12.5px; }
.src-tag { color: var(--tc-gold); font-size: 11px; margin-left: auto; }
.src-text { font-size: 12px; color: var(--tc-muted); line-height: 1.6; margin: 0; }
/* ---- 推理依据面板 ---- */
#tc-reason { background: var(--tc-card); border: 1px solid var(--tc-line); border-radius: 10px;
  padding: 14px 16px; margin-top: 10px; box-shadow: 0 2px 10px rgba(30,78,121,.06); }
#tc-reason .src-title { color: var(--tc-green); font-weight: 700; font-size: 14px;
  padding-bottom: 8px; border-bottom: 2px solid var(--tc-green); margin-bottom: 10px;
  display: flex; align-items: baseline; gap: 8px; }
.rx-title-note { font-weight: 400; font-size: 11px; color: var(--tc-muted); }
.rx-sub { font-size: 13px; font-weight: 700; color: var(--tc-ink); margin: 12px 0 6px; }
.rx-sub:first-of-type { margin-top: 2px; }
.rx-hint { font-weight: 400; font-size: 11px; color: var(--tc-muted); margin-left: 8px; }
.rx-note { font-size: 11.5px; color: var(--tc-muted); line-height: 1.6; margin: 4px 0 8px; }
.rx-warn2 { color: var(--tc-gold); }
.rx-card { border-radius: 8px; padding: 10px 12px; margin: 8px 0; border: 1px solid var(--tc-line); }
.rx-danger { background: #fdf3f3; border-left: 3px solid #b3453f; }
.rx-guard { background: #f7f9fc; border-left: 3px solid var(--tc-gold); }
.rx-h { font-size: 12.5px; font-weight: 700; margin-bottom: 6px; }
.rx-danger .rx-h { color: #b3453f; }
.rx-guard .rx-h { color: #8a6a2f; }
.rx-warn-row { font-size: 12px; margin-bottom: 6px; }
.rx-tag { font-size: 10.5px; color: #fff; background: #b3453f; border-radius: 4px;
  padding: 1px 6px; margin-left: 6px; }
.rx-small { font-size: 11px; color: var(--tc-muted); line-height: 1.55; margin-top: 3px; }
.rx-item { border: 1px solid var(--tc-line); border-left: 3px solid var(--tc-green2);
  border-radius: 8px; padding: 9px 11px; margin-bottom: 8px; background: #fafcff; }
.rx-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.rx-rank { background: var(--tc-green); color: #fff; width: 18px; height: 18px;
  border-radius: 50%; font-size: 10.5px; display: inline-flex; align-items: center;
  justify-content: center; }
.rx-pill { margin-left: auto; font-size: 10.5px; color: var(--tc-green);
  border: 1px solid var(--tc-green2); border-radius: 999px; padding: 1px 8px; }
.rx-cid { font-size: 10px; color: var(--tc-muted); font-family: Consolas, monospace; }
.rx-bar { height: 4px; background: #e8eef5; border-radius: 2px; margin: 6px 0 4px; }
.rx-bar i { display: block; height: 4px; border-radius: 2px;
  background: linear-gradient(90deg, var(--tc-green2), var(--tc-green)); }
.rx-row { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; margin: 3px 0; }
.rx-lab { font-size: 11px; color: var(--tc-muted); min-width: 62px; }
.rx-chip { font-size: 11px; background: #eef4fa; color: var(--tc-green);
  border-radius: 4px; padding: 1px 6px; }
.rx-anti .rx-chip { background: #fdf0ef; color: #a8514b; }
.rx-miss .rx-chip { background: #f6f6f6; color: #7b8794; }
.rx-chip2 { background: #f2f6fb; }
.rx-dis { font-size: 11.5px; color: var(--tc-gold); }
.rx-sent { display: flex; gap: 8px; font-size: 12px; line-height: 1.65;
  padding: 4px 0; border-bottom: 1px dashed var(--tc-line); }
.rx-sent:last-of-type { border-bottom: none; }
.rx-no { color: var(--tc-green2); flex: none; }
.rx-stext { flex: 1; color: var(--tc-ink); }
.rx-src { flex: none; font-size: 10.5px; color: var(--tc-muted); }
.rx-unsup .rx-stext { color: #a8514b; }
.rx-unsup .rx-src { color: #a8514b; font-weight: 600; }
.gr-button { border-radius: 8px !important; }
footer { display: none !important; }
"""

with gr.Blocks(title="中医药智能问答系统（RAG）") as demo:
    gr.HTML(TOP_BANNER, elem_id="tc-top")

    with gr.Tabs():
        with gr.Tab("智能问答"):
            with gr.Row():
                with gr.Column(scale=4):
                    chatbot = gr.Chatbot(
                        label="问答记录", height=430, render_markdown=True,
                        placeholder="请输入中医药相关问题，例如：四君子汤由哪些中药组成？",
                        elem_id="tc-chat",
                    )
                    with gr.Row():
                        qbox = gr.Textbox(
                            label="您的问题", placeholder="输入问题后按 Enter 或点击「发送」",
                            scale=5, elem_id="tc-input",
                        )
                        send_btn = gr.Button("发送", variant="primary", scale=1)
                        clear_btn = gr.Button("清空", scale=1)
                    source_box = gr.HTML(SOURCE_PLACEHOLDER, elem_id="tc-source-display")
                    reason_box = gr.HTML(REASON_PLACEHOLDER, elem_id="tc-reason-display")
                with gr.Column(scale=1, min_width=250):
                    gr.HTML(SIDE_BAR, elem_id="tc-sidebar-wrap")
                    gr.Examples(
                        examples=[
                            ["咳嗽三天，痰白清稀，怕冷，舌淡苔薄白，脉浮紧，可能是什么证？"],
                            ["「四君子汤」由哪些中药组成？主治什么？"],
                            ["甘草与甘遂同用会有什么后果？"],
                        ],
                        inputs=qbox, label="示例问题",
                    )

            state = gr.State(RL.ConsultState())
            qbox.submit(submit_question, [qbox, chatbot, state],
                        [chatbot, qbox, source_box, reason_box, state])
            send_btn.click(submit_question, [qbox, chatbot, state],
                           [chatbot, qbox, source_box, reason_box, state])
            clear_btn.click(reset_chat, [], [chatbot, qbox, source_box, reason_box, state])

        with gr.Tab("历史记录"):
            stats_md = gr.HTML(history_stats(), elem_id="tc-stats")
            with gr.Row():
                kw = gr.Textbox(label="关键词（匹配问题 / 答案 / 来源）", placeholder="如：四君子汤")
                start = gr.Textbox(label="起始日期", placeholder="YYYY-MM-DD，留空不限")
                end = gr.Textbox(label="结束日期", placeholder="YYYY-MM-DD，留空不限")
            with gr.Row():
                search_btn = gr.Button("查询历史", variant="primary")
                recent_btn = gr.Button("最近 20 条")
                export_btn = gr.Button("导出 CSV")
                clear_btn2 = gr.Button("清空全部历史")
            result_df = gr.DataFrame(
                value=records_to_df(H.query_history(limit=20)),
                headers=["时间", "问题", "答案摘要", "参考来源"],
                label="历史问答记录", wrap=True, max_height=460,
            )
            status_md = gr.Markdown("显示最近 20 条记录。")
            search_btn.click(do_search, [kw, start, end], [stats_md, result_df, status_md])
            recent_btn.click(do_recent, [], [stats_md, result_df, status_md])
            clear_btn2.click(do_clear, [], [stats_md, result_df, status_md])
            export_file = gr.File(label="导出文件")
            export_btn.click(do_export, [], [export_file])

        with gr.Tab("系统说明"):
            gr.Markdown(ABOUT_MD)

if __name__ == "__main__":
    # 2026-12-22：支持环境变量覆盖监听地址/端口，便于 Docker 与局域网部署；
    # 不设置时保持默认 127.0.0.1:7860，本机使用行为不变。
    HOST = os.environ.get("TCM_WEB_HOST", "127.0.0.1")
    PORT = int(os.environ.get("TCM_WEB_PORT", "7860"))
    SHARE = os.environ.get("TCM_WEB_SHARE", "0") == "1"
    print(f"访问地址：http://{HOST}:{PORT}", flush=True)
    try:
        demo.launch(server_name=HOST, server_port=PORT, share=SHARE,
                    css=CSS, theme=gr.themes.Soft(primary_hue="blue"))
    except OSError as e:
        if "Cannot find empty port" in str(e):
            print(f"⚠️ {PORT} 端口已被占用 —— 说明网页问答服务已经在运行了。")
            print(f"   请直接打开浏览器访问： http://127.0.0.1:{PORT}")
        else:
            raise
