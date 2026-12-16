#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""PPT 完整构建流程（一次跑完，避免重复插入）
  1) 修正 P5 引用错误 0.483 → 0.446（表格值）
  2) 新增 P8 Survey 三代范式
  3) 新增 P9 实验A 混合检索 α
  4) 新增 P10 实验D 上下文策展
  5) 新增 P11 实验C 鲁棒性四能力（直接用最终版式，含实测数据）
  6) 顺延并补齐页码
  7) 修正副标题宽度，避免与右侧标题重叠
前提：PPT 已恢复到 16 页原始态
"""
import json, os, subprocess

SKILL = r"C:\Users\24706\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-pptx\5.9.2-wb.42136757.g0b5051be.hd4338c001c60\skills\workbuddy-pptx"
FID = "C:/Users/24706/Desktop/文献精读与改进方案_完整版_2026-11-02.pptx"
OUTD = r"D:\tcm-ft\outputs\exp_survey"

NAVY = "1F3A5F"; GOLD = "C08A2E"; GRAY = "5B7C99"; DARK = "2B2B2B"
BG = "F2F5F8"; CREAM = "FBF3E2"; GREEN_BG = "E9F2EC"; GREEN = "3B7D11"
RED = "C0392B"; BLUE = "378ADD"; RED_BG = "FCECEA"


def call(tool, params):
    args = ["python", "scripts/edsdk.py", "call", tool, "--json", json.dumps(params, ensure_ascii=False)]
    r = subprocess.run(args, cwd=SKILL, capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        print(f"  [FAIL] {tool}: {out[:200]}"); return None
    if out.startswith("{"):
        try:
            d = json.loads(out.split("\n")[0])
            if d.get("ok") is False:
                print(f"  [FAIL] {tool}: {str(d.get('error'))[:200]}"); return None
            return d
        except Exception:
            return out
    return out


def add_slide(index):
    return call("slide_add_slide", {"file_id": FID, "index": index, "layout_index": 6})


def add_text(page, x, y, w, h, text, size=13, color=DARK):
    return call("slide_add_text", {"file_id": FID, "page_index": page, "x": x, "y": y,
                                   "w": w, "h": h, "text": text, "font_size": size,
                                   "font_color": color, "font_name": "微软雅黑"})


def add_rect(page, x, y, w, h, fill):
    return call("slide_add_shape", {"file_id": FID, "page_index": page, "x": x, "y": y,
                                    "w": w, "h": h, "shape_type": "rect", "fill_color": fill})


def add_img(page, x, y, w, h, path):
    return call("slide_add_image", {"file_id": FID, "page_index": page,
                                    "x": x, "y": y, "w": w, "h": h, "image": path})


def header(page, title, subtitle, pageno):
    add_text(page, 45, 18, 871, 48, title, size=26, color=NAVY)
    add_rect(page, 46, 69, 868, 2, NAVY)
    if subtitle:
        add_text(page, 45, 76, 560, 26, subtitle, size=11, color=GRAY)
    add_text(page, 886, 498, 54, 29, str(pageno), size=12, color=GRAY)


def tipbar(page, y, text, bar_color=GOLD, bg=CREAM, h=64, size=12, w=857):
    add_rect(page, 52, y, w, h, bg)
    add_rect(page, 52, y, 4, h, bar_color)
    add_text(page, 68, y + 7, w - 20, h - 12, text, size=size, color=bar_color)


def footnote(page, text, y=462):
    add_text(page, 52, y, 820, 30, text, size=10, color=GRAY)


# ============ 1) 修正 P5 的 0.483 ============
print("=== 1) 修正 P5 引用错误 ===")
info = call("slide_get_page_info", {"file_id": FID, "page_index": 4})
for sh in info["shapes"]:
    if (sh.get("text") or "") and "0.483" in sh["text"]:
        call("slide_set_text", {"file_id": FID, "page_index": 4, "shape_id": sh["id"],
                                "text": sh["text"].replace("0.483", "0.446（表格值）")})
        print("  已改 0.483 → 0.446（表格值）")
        add_rect(4, 52, 452, 857, 13, "FFF6E5")
        add_text(4, 60, 445, 840, 13,
                 "口径说明：论文正文写 0.483，但 Table 1 中该配置 Avg 实为 0.446（0.483 未出现在任何表格中），此处以表格值为准。",
                 size=10, color=GOLD)

# ============ 2) P8 Survey 三代范式 ============
print("\n=== 2) 新增 P8 Survey 三代范式 ===")
add_slide(7)
header(7, "论文三：Gao Survey —— RAG 的全景地图与三代范式",
       "Gao et al., RAG for Large Language Models: A Survey, arXiv:2312.10997 v5 (2024-03)", 8)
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
for i, (name, sub, accent, bgc, lines) in enumerate(cols):
    x = 52 + i * 291
    add_rect(7, x, 110, 273, 248, bgc)
    add_rect(7, x, 110, 273, 3, accent)
    add_text(7, x + 14, 120, 250, 24, name, size=15, color=NAVY)
    add_text(7, x + 14, 143, 250, 20, sub, size=10.5, color=accent)
    add_text(7, x + 14, 168, 250, 182, "\r".join(lines), size=10, color=DARK)
tipbar(7, 372,
        "Survey 的价值是「地图」不是「结论」：它告诉你某个技术属于哪一格、有哪些已知坑；具体哪个方法最好，由论文一用实验填格子。"
        "　UniRAG 正是 Modular RAG 思路的极致落地——把「改写」与「编码」合并成一个模型。")
footnote(7, "来源：Gao et al. 2024, §II（Figure 3 三代范式）、§III-IV（模块算法谱系）。综述为叙述性综述，不产出受控实验结果。")

# ============ 3) P9 实验A ============
print("\n=== 3) 新增 P9 实验A ===")
add_slide(8)
header(8, "补充实验 A：混合检索权重 α 实测 —— 稀疏与稠密确实互补",
       "对应 Survey §III-D Mix/Hybrid Retrieval 与 Wang 2024 Table 9（α=0.3）；本项目 358 题 / 68868 块实测", 9)
add_img(8, 52, 92, 560, 209, os.path.join(OUTD, "fig_expA_alpha.png"))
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
tipbar(8, 372,
        "启示：Wang 的 α=0.3 是英文通用域的最优值，中医语料上不适用；且我们已用 RRF+重排（0.4561）超过线性加权最优，"
        "说明「先做重排」的优先级应高于「调融合权重」。", bg=GREEN_BG, bar_color=GREEN)
footnote(8, "数据来源：本项目 outputs/exp_survey/expA_hybrid_alpha.json。Sh = α·Ss + (1-α)·Sd，Ss/Sd 经 min-max 归一化，top-5。")

# ============ 4) P10 实验D ============
print("\n=== 4) 新增 P10 实验D ===")
add_slide(9)
header(9, "补充实验 D：上下文策展实测 —— 「检索越多越好」是误解",
       "对应 Survey §IV-A Context Selection/Compression 与 Wang 2024 §3.6（Recomp 最优、LongLLMLingua 改写语义）", 10)
add_img(9, 52, 92, 560, 197, os.path.join(OUTD, "fig_expD_curation.png"))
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
        "现有 1643 字上下文有近一半是冗余，Recomp 式抽取是低风险高收益的下一步。", bg=GREEN_BG, bar_color=GREEN)
footnote(9, "数据来源：本项目 outputs/exp_survey/expD_context_curation.json（358 题）。术语覆盖率以评测集参考答案中医药术语为基准。")

# ============ 5) P11 实验C（含最终实测数据 + 图表） ============
print("\n=== 5) 新增 P11 实验C ===")
add_slide(10)
header(10, "补充实验 C：鲁棒性四能力实测 —— 补上项目此前完全缺失的安全维度",
       "对应 Survey §VI-C 四项必备能力：噪声鲁棒 / 负向拒答 / 信息整合 / 反事实鲁棒", 11)

# 左图
add_img(10, 52, 90, 500, 158, os.path.join(OUTD, "fig_expC_robustness.png"))

# 右上：实测表
add_text(10, 570, 90, 340, 22, "实测结果（生成评测）", size=13, color=NAVY)
hdr = [("实验臂", 128), ("ROUGE-L", 72), ("幻觉词", 62), ("拒答率", 78)]
tx, ty = 570, 114
add_rect(10, tx, ty, 340, 22, "E8EEF4")
cx = tx
for name, w in hdr:
    add_text(10, cx + 6, ty + 3, w - 12, 17, name, size=10.5, color=NAVY)
    cx += w
rows = [
    ("干净基线", "23.24", "0.66", "0.0%"),
    ("＋噪声", "22.56", "0.30", "0.3%"),
    ("＋反事实", "24.01", "0.35", "0.0%"),
    ("负向拒答", "21.64", "0.44", "0.0%"),
]
ry = ty + 23
for i, vals in enumerate(rows):
    add_rect(10, tx, ry, 340, 23, BG if i % 2 == 0 else "FFFFFF")
    cx = tx
    for j, (name, w) in enumerate(hdr):
        add_text(10, cx + 6, ry + 3, w - 12, 18, vals[j], size=10.5,
                 color=NAVY if j == 0 else DARK)
        cx += w
    ry += 24

# 左下：结论卡①
add_rect(10, 52, 258, 424, 96, GREEN_BG)
add_rect(10, 52, 258, 424, 3, GREEN)
add_text(10, 66, 266, 400, 20, "① 抗扰动：比想象中稳", size=13, color=GREEN)
add_text(10, 66, 289, 400, 62,
         "· 加噪后 ROUGE-L 22.56（基线 23.24，↓0.69）\r"
         "· 加噪后幻觉词 0.30，低于基线 0.66\r"
         "· 反事实伪证据置首位，幻觉词仍仅 0.35\r"
         "　（同题基线 1.121 → 0.350，明显下降）\r"
         "→ 系统未照抄伪证据（伪证据术语覆盖 0.431 = 基线 0.431，零泄漏）",
         size=9.5, color=DARK)

# 右下：结论卡②
add_rect(10, 487, 258, 424, 96, RED_BG)
add_rect(10, 487, 258, 424, 3, RED)
add_text(10, 501, 266, 400, 20, "② 短板：几乎不会拒答", size=13, color=RED)
add_text(10, 501, 289, 400, 62,
         "· 语料真无答案的 358 题，拒答率 0.0%\r"
         "· 基座模型同样 0.3% → 加检索也没改善\r"
         "· 术语覆盖率 0.209，与基座 0.341 相当\r"
         "→ 医疗场景「答不出」比「答错」更安全\r"
         "→ 这比 ROUGE 更该写进毕设验收指标",
         size=9.5, color=DARK)

# 实验设计
add_text(10, 52, 364, 857, 20, "实验设计（可复现 · 三组扰动 + 一项已放弃的尝试）", size=12.5, color=NAVY)
add_text(10, 52, 386, 857, 58,
         "· 噪声集 358 题：挑「与问题字面重叠 ≥32%、但不含答案术语」的块，插入 top-5 第 2、4 位　· 反事实集 157 题：功效词替换为相反词（温中→清热、补气→破气…）生成伪证据置首位；"
         "构造时强制校验伪证据不含参考答案任何术语片段与 6 字连续片段，泄漏的 201 题直接剔除\r"
         "· 负向集 358 题：问题改写为「产地 / 炮制 / 现代药理成分」等语料几乎不覆盖的问法，其中 91.9% 经校验确为真无答案　"
         "· 另：查询分类启发式判别器实测区分度 -0.018（几无区分力）、仅省 10.9% 检索 → 中医知识密集型 QA 上查询分类价值有限，已放弃该改进项",
         size=9.5, color=DARK)

# 底部结论条（y=452，h=4 + 文本 458..492，不越界）
add_rect(10, 52, 452, 857, 4, GOLD)
add_text(10, 52, 460, 857, 32,
         "结论：抗扰动能力已达标（噪声↓0.69、反事实未照抄），但「不敢拒答」是真实短板 —— 下一步应在生成侧加证据一致性校验与拒答机制，把安全维度纳入验收指标。",
         size=11.5, color=GOLD)

call("save_file", {"file_id": FID})
print("\n=== 6) 页码修正 ===")
for pi in range(11, 17):
    info = call("slide_get_page_info", {"file_id": FID, "page_index": pi})
    if not isinstance(info, dict):
        continue
    for sh in info["shapes"]:
        t = (sh.get("text") or "").strip()
        if sh.get("w") == 54 and sh.get("h") == 29 and t.isdigit() and int(t) != pi + 1:
            call("slide_set_text", {"file_id": FID, "page_index": pi,
                                    "shape_id": sh["id"], "text": str(pi + 1)})
            print(f"  p{pi+1}: {t} → {pi+1}")
for pi in range(17, 20):
    info = call("slide_get_page_info", {"file_id": FID, "page_index": pi})
    if not isinstance(info, dict):
        continue
    has = any((sh.get("w") == 54 and sh.get("h") == 29 and (sh.get("text") or "").strip().isdigit())
               for sh in info["shapes"])
    if not has:
        add_text(pi, 886, 498, 54, 29, str(pi + 1), size=12, color=GRAY)
        print(f"  p{pi+1}: 补页码")
call("save_file", {"file_id": FID})
print("\n完成")
