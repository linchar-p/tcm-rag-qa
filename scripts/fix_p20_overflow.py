#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""修复 p20：删除自动扩宽的旧文本块，改用固定尺寸新块"""
import json, subprocess

SKILL = r"C:\Users\24706\.workbuddy\plugins\cache\workbuddy-builtin\workbuddy-pptx\5.9.2-wb.42136757.g0b5051be.hd4338c001c60\skills\workbuddy-pptx"
FID = "C:/Users/24706/Desktop/文献精读与改进方案_完整版_2026-11-02.pptx"
PI = 19
GRAY = "5B7C99"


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


# 1) 删除两个溢出的块
info = call("slide_get_page_info", {"file_id": FID, "page_index": PI})
kill = []
for sh in info["shapes"]:
    t = (sh.get("text") or "").strip()
    if t.startswith("[1]") or t.startswith("适用范围说明"):
        kill.append(sh["id"])
for sid in kill:
    call("slide_remove_shapes", {"file_id": FID, "page_index": PI, "shape_ids": [sid]})
print(f"  移除 {len(kill)} 个溢出块")

# 2) 新建固定尺寸块
add_text = lambda x, y, w, h, txt, size, color: call("slide_add_text", {
    "file_id": FID, "page_index": PI, "x": x, "y": y, "w": w, "h": h,
    "text": txt, "font_size": size, "font_color": color, "font_name": "微软雅黑"})

add_text(52, 92, 857, 196,
         "[1] Wang, X. et al. Searching for Best Practices in Retrieval-Augmented Generation. "
         "EMNLP 2024, pp. 17716–17736. 复旦大学 FudanNLP。代码：github.com/FudanDNN-NLP/RAG\r"
         "[2] Li, R. et al. UniRAG: Unified Query Understanding Method for Retrieval Augmented Generation. "
         "ACL 2025 (Long Papers), pp. 14163–14178. 中国科学技术大学。\r"
         "[3] Gao, Y. et al. Retrieval-Augmented Generation for Large Language Models: A Survey. "
         "arXiv:2312.10997 v5 (2024-03). 同济大学 / 复旦大学。\r"
         "\r"
         "本轮补充实验数据来源（均为本项目实测，可复现）：\r"
         "· 实验 A 混合检索权重 α 扫描　　→ outputs/exp_survey/expA_hybrid_alpha.json\r"
         "· 实验 B 查询分类启发式判别　　→ outputs/exp_survey/expB_adaptive_retrieval.json\r"
         "· 实验 C 鲁棒性四能力（3 组扰动 + 生成评测）→ outputs/exp_survey/expC_robustness_gen.json\r"
         "· 实验 D 上下文策展四策略对比　→ outputs/exp_survey/expD_context_curation.json",
         11.5, "2B2B2B")

add_text(52, 296, 857, 84,
         "适用范围说明（重要）\r"
         "三篇论文的实验均基于英文与通用/西医数据集，增益数值不能直接套用到中医场景。本报告中所有「我方」数字均为本项目实测"
         "（358 题开放问答 + 800 题 TCMQA，语料 68868 块）；论文结论仅作为「改进方向的依据」，每一步改动都将用同一套评测集重新验证后再采纳。\r"
         "其中 [3] 为叙述性综述，不产出受控实验结果，本报告中仅引用其分类框架与评测口径；凡涉及具体数值优劣的结论，均以我方在自有数据上的实测为准。",
         12.5, "C08A2E")

call("save_file", {"file_id": FID})
print("完成")
