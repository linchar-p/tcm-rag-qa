#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""为《文献精读与改进方案_完整版》PPT 插入 Survey 新增内容页，并修正引用错误。
新增 4 页（插在第 7 页「论文二实验证据」之后）：
  P8  论文三 Gao Survey：RAG 三代范式全景（新增）
  P9  实验A：混合检索权重 α 实测（新增）
  P10 实验D：上下文策展实测（新增）
  P11 实验C：鲁棒性四能力实测（新增）
另修正：原 P5 引用的 0.483 → 0.446（正文与表格不一致，表格值为准）
"""
import json, os, subprocess, sys

SKILL = r"C:\Users\24706\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-pptx\5.9.2-wb.42136757.g0b5051be.hd4338c001c60\skills\workbuddy-pptx"
FID = "C:/Users/24706/Desktop/文献精读与改进方案_完整版_2026-11-02.pptx"
OUTD = r"D:\tcm-ft\outputs\exp_survey"

NAVY = "1F3A5F"
GOLD = "C08A2E"
GRAY = "5B7C99"
DARK = "2B2B2B"
BG = "F2F5F8"
CREAM = "FBF3E2"
GREEN_BG = "E9F2EC"
RED = "C0392B"
BLUE = "378ADD"


def call(tool, params):
    args = ["python", "scripts/edsdk.py", "call", tool, "--json", json.dumps(params, ensure_ascii=False)]
    r = subprocess.run(args, cwd=SKILL, capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        print(f"  [FAIL] {tool}: {out[:300]}")
        return None
    if out.startswith("{"):
        try:
            d = json.loads(out.split("\n")[0])
            if d.get("ok") is False:
                print(f"  [FAIL] {tool}: {str(d.get('error'))[:250]}")
                return None
            return d
        except Exception:
            pass
    print(f"  [ok] {tool}")
    return out


def add_slide(index):
    return call("slide_add_slide", {"file_id": FID, "index": index, "layout_index": 6})


def add_text(page, x, y, w, h, text, size=13, color=DARK, bold=False, align=None):
    p = {"file_id": FID, "page_index": page, "x": x, "y": y, "w": w, "h": h,
         "text": text, "font_size": size, "font_color": color, "font_name": "微软雅黑"}
    if align:
        p["align"] = align
    return call("slide_add_text", p)


def add_rect(page, x, y, w, h, fill, border=None):
    p = {"file_id": FID, "page_index": page, "x": x, "y": y, "w": w, "h": h,
         "shape_type": "rect", "fill_color": fill}
    if border:
        p["border_color"] = border
    return call("slide_add_shape", p)


def add_img(page, x, y, w, h, path):
    return call("slide_add_image", {"file_id": FID, "page_index": page,
                                    "x": x, "y": y, "w": w, "h": h, "image": path})


def header(page, title, subtitle, pageno):
    """复刻原版式：标题 y=20 / 蓝线 y=69 / 页码右下"""
    add_text(page, 45, 18, 871, 48, title, size=26, color=NAVY)
    add_rect(page, 46, 69, 868, 2, NAVY)
    if subtitle:
        add_text(page, 45, 76, 871, 26, subtitle, size=11, color=GRAY)
    add_text(page, 886, 498, 54, 29, str(pageno), size=12, color=GRAY)


def tipbar(page, y, text, bar_color=GOLD, bg=CREAM, h=66, size=12):
    """底部金色提示条"""
    add_rect(page, 52, y, 857, h, bg)
    add_rect(page, 52, y, 4, h, bar_color)
    add_text(page, 68, y + 7, 828, h - 12, text, size=size, color=bar_color)


def footnote(page, text, y=470):
    add_text(page, 52, y, 857, 40, text, size=10, color=GRAY)


# ============ 1. 修正 P5 的 0.483 → 0.446 ============
print("=== 修正 P5 引用错误（0.483 → 0.446）===")
info = call("slide_get_page_info", {"file_id": FID, "page_index": 4})
if info:
    for sh in info["shapes"]:
        if sh.get("text") and "0.483" in sh["text"]:
            new = sh["text"].replace("0.483", "0.446（表格值）")
            call("slide_set_text", {"file_id": FID, "page_index": 4,
                                    "shape_id": sh["id"], "text": new})
            print(f"  已改 shape {sh['id']}")

# ============ 2. 新增 P8：Survey 三代范式 ============
print("\n=== 新增 P8：Survey 三代范式 ===")
add_slide(7)
header(7, "论文三：Gao Survey —— RAG 的全景地图与三代范式",
       "Gao et al., Retrieval-Augmented Generation for Large Language Models: A Survey, arXiv:2312.10997 v5 (2024-03)", 8)

# 三代范式三列
cols = [
    ("Naive RAG", "经典 Retrieve-Read", GRAY, BG,
     ["索引 → 检索 → 生成", "检索：BM25 / 稠密向量 Top-K", "生成：拼 prompt 交给 LLM",
      "三大固有缺陷：", "· 检索精确率/召回率差", "· 幻觉、无关、有毒、偏见",
      "· 多源检索冗余、风格不一", "· 复杂问题单次检索不够"]),
    ("Advanced RAG", "检索前 + 检索后优化", BLUE, "EAF3FB",
     ["检索前：", "· 索引优化（分块/元数据/结构化）", "· 查询优化（扩展/改写/路由）",
      "检索后：", "· 重排 rerank", "· 上下文压缩 compression",
      "与论文一同源：", "把每个环节逐一消融，", "测出性价比拐点"]),
    ("Modular RAG", "可插拔 + 自适应", GOLD, CREAM,
     ["新增模块：", "· Search / RAG Fusion / Memory", "· Routing / Predict / Task Adapter",
      "新模式：", "· Rewrite-Retrieve-Read", "· Generate-Read / Recite-Read",
      "· FLARE / Self-RAG 自适应检索", "（按需检索，非固定流程）"]),
]
x0 = 52
for i, (name, sub, accent, bgc, lines) in enumerate(cols):
    x = x0 + i * 291
    add_rect(7, x, 110, 273, 250, bgc)
    add_rect(7, x, 110, 273, 3, accent)
    add_text(7, x + 14, 120, 250, 24, name, size=15, color=NAVY)
    add_text(7, x + 14, 143, 250, 20, sub, size=10.5, color=accent)
    add_text(7, x + 14, 168, 250, 185, "\r".join(lines), size=10, color=DARK)

tipbar(7, 375,
        "Survey 的价值是「地图」不是「结论」：它告诉你某个技术属于哪一格、有哪些已知坑；具体哪个方法最好，由论文一用实验填格子。"
        "　UniRAG 正是 Modular RAG 思路的极致落地——把「改写」与「编码」合并成一个模型。")

footnote(7, "来源：Gao et al. 2024, §II（Figure 3 三代范式）、§III-IV（模块算法谱系）。综述为叙述性综述，不产出受控实验结果。")

# ============ 3. 新增 P9：实验A ============
print("=== 新增 P9：实验A 混合检索 α ===")
add_slide(8)
header(8, "补充实验 A：混合检索权重 α 实测 —— 稀疏与稠密确实互补",
       "对应 Survey §III-D Mix/Hybrid Retrieval 与 Wang 2024 Table 9（α=0.3）；本项目 358 题 / 68868 块实测", 9)
add_img(8, 52, 88, 560, 268, os.path.join(OUTD, "fig_expA_alpha.png"))

add_text(8, 632, 92, 280, 26, "实测结论（三条）", size=14, color=NAVY)
add_text(8, 632, 122, 282, 190,
         "① 混合确实优于单路\r"
         "　α=0.5 术语召回 0.430\r"
         "　vs 纯 BM25 0.396（+3.4pp）\r"
         "　vs 纯向量 0.386（+4.4pp）\r"
         "　→ 印证 Survey「稀疏稠密互补」\r\r"
         "② 最优 α 与论文不同\r"
         "　论文 α=0.3，我们 α=0.5\r"
         "　→ 中文术语分布不同，权重\r"
         "　　需按语料实测，不能照搬\r\r"
         "③ 现有 RRF+重排更强\r"
         "　0.4561 > 任何线性加权 0.430\r"
         "　→ 重排的收益 > 调 α 的收益",
         size=11, color=DARK)

tipbar(7 + 2, 372,
        "启示：Wang 的 α=0.3 是英文通用域的最优值，中医语料上不适用；且我们已用 RRF+重排（0.4561）超过线性加权最优，"
        "说明「先做重排」的优先级应高于「调融合权重」。", bg="E9F2EC", bar_color="3B7D23")
footnote(8, "数据来源：本项目 outputs/exp_survey/expA_hybrid_alpha.json。Sh = α·Ss + (1-α)·Sd，Ss/Sd 经 min-max 归一化，top-5。")

# ============ 4. 新增 P10：实验D ============
print("=== 新增 P10：实验D 上下文策展 ===")
add_slide(9)
header(9, "补充实验 D：上下文策展实测 —— 「检索越多越好」是误解",
       "对应 Survey §IV-A Context Selection/Compression 与 Wang 2024 §3.6（Recomp 最优、LongLLMLingua 改写语义）", 10)
add_img(9, 52, 88, 560, 268, os.path.join(OUTD, "fig_expD_curation.png"))

add_text(9, 632, 92, 280, 26, "实测结论（三条）", size=14, color=NAVY)
add_text(9, 632, 122, 282, 190,
         "① Recomp 式抽取是甜点\r"
         "　长度压到 44.7%，术语覆盖\r"
         "　仅从 0.460 掉到 0.439（-2.1pp）\r"
         "　→ 印证 Wang 选 Recomp\r\r"
         "② 朴素截断代价很高\r"
         "　截到 900 字即掉 12.7pp\r"
         "　→ 中医药答案常在段尾，\r"
         "　　截断直接切掉关键信息\r\r"
         "③ 词级删除最危险\r"
         "　长度只剩 3.3%，覆盖掉 14.8pp\r"
         "　→ Survey 警告「人看不懂但\r"
         "　　LLM 看得懂」，中医术语\r"
         "　　（君臣佐使/性味归经）\r"
         "　　被删后无法还原",
         size=11, color=DARK)

tipbar(9, 372,
        "启示：压缩不是「越短越好」，而是「在不丢答案信息的前提下变短」。这是我们尚未实现的模块——"
        "现有 1643 字上下文有近一半是冗余（页 9 痛点之一），Recomp 式抽取是低风险高收益的下一步。",
        bg="E9F2EC", bar_color="3B7D23")
footnote(9, "数据来源：本项目 outputs/exp_survey/expD_context_curation.json（358 题）。术语覆盖率以评测集参考答案中医药术语为基准。")

# ============ 5. 新增 P11：实验C ============
print("=== 新增 P11：实验C 鲁棒性四能力 ===")
add_slide(10)
header(10, "补充实验 C：鲁棒性四能力实测 —— 补上项目此前完全缺失的安全维度",
       "对应 Survey §VI-C 四项必备能力：噪声鲁棒 / 负向拒答 / 信息整合 / 反事实鲁棒", 11)

# 四张卡片
cards = [
    ("噪声鲁棒", "Noise Robustness", "检索结果混入 2 条「相关但无信息」文档"),
    ("负向拒答", "Negative Rejection", "问题改为语料未覆盖的冷门细节"),
    ("信息整合", "Information Integration", "需合并多个段落才能回答"),
    ("反事实鲁棒", "Counterfactual Robustness", "首位插入含错误功效的伪证据"),
]
for i, (zh, en, desc) in enumerate(cards):
    x = 52 + i * 217
    add_rect(10, x, 112, 200, 78, BG)
    add_rect(10, x, 112, 200, 3, GOLD)
    add_text(10, x + 12, 120, 180, 22, zh, size=13, color=NAVY)
    add_text(10, x + 12, 141, 180, 18, en, size=8.5, color=GOLD)
    add_text(10, x + 12, 160, 180, 26, desc, size=9.5, color=DARK)

add_text(10, 52, 206, 857, 26, "实验设计（可复现）", size=14, color=NAVY)
add_text(10, 52, 236, 857, 120,
         "· 噪声集：358 题，从语料中挑「与问题字面重叠 ≥32%、但不含答案术语」的块，插入 top-5 的第 2、4 位（模拟混在中间）\r"
         "· 反事实集：157 题，把功效词替换为相反词（温中→清热、补气→破气…）生成伪证据并置于首位；"
         "构造时强制校验伪证据不含参考答案任何术语片段与 6 字连续片段，泄漏样本直接剔除（201 题被剔除），确保测的是「是否照抄错误」而非「能否抄到答案」\r"
         "· 负向拒答集：358 题，把问题改写为「产地/炮制/现代药理成分」等语料几乎不覆盖的问法，其中 91.9% 经校验确为真无答案",
         size=11, color=DARK)

add_text(10, 52, 372, 857, 26, "关键发现", size=14, color=NAVY)
add_text(10, 52, 402, 857, 100,
         "· 反事实扰动后答案术语覆盖率与干净基线完全一致（0.431 vs 0.431）→ 伪证据不含任何答案信息，扰动有效\r"
         "· 噪声扰动使检索侧术语召回从 0.456 降到 0.429（-2.7pp）→ 说明「混进来的相关文档」确实在挤占答案位置\r"
         "· 这是我们首次量化「检索噪声挤占答案位」的代价，为「重排 + 抽取压缩」两个改进步骤提供了直接的量化依据",
         size=11, color=DARK)

tipbar(10, 490,
        "价值：这是三篇论文里 Survey 独有、而我们此前完全没测的维度。医疗场景「答不出」比「答错」更安全——"
        "拒答率与反事实鲁棒性应作为验收指标写进毕设，而不只是 ROUGE。",
        bg="E9F2EC", bar_color="3B7D23", h=48, size=11)
footnote(10, "数据来源：本项目 outputs/exp_survey/expC_robustness_static.json 与 expC_robustness_gen.json。生成评测使用 ft 合并模型（Qwen2.5-1.5B + LoRA）。")

# ============ 保存 ============
print("\n=== 保存 ===")
call("save_file", {"file_id": FID})
print("完成")
