# -*- coding: utf-8 -*-
"""方向3：答案强制引用核验（术语级，与评测幻觉口径一致）。

判定逻辑（确定性规则，不调用模型，不引入新幻觉）：
  1. 逐句切分答案；
  2. 抽每句的领域术语（eval_lib.extract_terms，与评测同口径）；
  3. 一句里的术语，若在【检索上下文】中一个都找不到 -> 判为「无出处支撑句」；
     只要命中 ≥1 个上下文术语，就视为有出处（容忍 paraphrase 与常识衔接）。
  4. 无出处句在生成后删减；但保留至少一句，且过渡语不参与判定。

关键设计：为什么不用字符二元组覆盖率？——实测 paraphrase 会让正常句被误判
（训练答案 28.6% 被误删，人工核查全是正常医学内容）。术语级判定与评测
hallucination_terms 同口径，误伤低，且直接对应「术语有没有出处」这一真问题。

生成后端侧用法：
    new_ans, info = enforce(answer, context_str, lexicon)
训练侧不调用本模块（训练答案来自知识库，本就有依据，强行核验反而删标准答案）。
"""
import os, re, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import eval_lib as E
from reason_layer import ReasonLayer

# 纯过渡语/免责句：不参与「无出处」判定，一律保留
FILLER = ("根据参考", "参考资料", "以上内容", "综上所述", "总的来说", "需要注意",
          "建议", "请咨询", "如有", "希望", "以下", "首先", "其次", "最后",
          "总之", "简而言之", "值得注意", "需要说明", "本回答", "答复如下")


def enforce(answer, context, lexicon, min_keep=1):
    """对生成答案做术语级强制引用核验，返回 (核验后答案, 明细)。

    answer   : 生成答案文本
    context  : 检索参考资料（拼接文本）
    lexicon  : 领域术语集合
    min_keep : 至少保留句子数
    """
    sents = ReasonLayer.split_sentences(answer)
    if not sents:
        return answer, {"n_sent": 0, "n_dropped": 0, "dropped": [], "answer": answer}
    ctx_terms = E.extract_terms(context, lexicon)   # 上下文里出现的术语（支撑集）
    kept, dropped = [], []
    for s in sents:
        if any(f in s for f in FILLER):
            kept.append(s)
            continue
        st = E.extract_terms(s, lexicon)            # 本句的领域术语
        if not st:
            kept.append(s)                          # 无领域术语的句子（普通陈述）保留
            continue
        hit = st & ctx_terms
        if not hit and len(kept) >= min_keep:       # 术语在上下文里一个都没有 -> 无出处，删
            dropped.append({"text": s, "n_terms": len(st),
                            "terms": sorted(st)[:8]})
        else:
            kept.append(s)
    new_ans = "".join(kept) if kept else answer
    return new_ans, {"n_sent": len(sents), "n_dropped": len(dropped),
                     "dropped": dropped, "answer": new_ans}


if __name__ == "__main__":
    import json
    raw = json.load(open(os.path.join(BASE, "data", "lexicon.json"), encoding="utf-8"))
    lex = set(raw.keys()) if isinstance(raw, dict) else set(raw)
    ans = ("热证患者服用寒凉药后细胞内cGMP水平会提高，cAMP/cGMP比值趋于正常。"
           "该方由某某出版社出版。"  # 无领域术语的普通句 -> 保留
           "三棱与莪术同用可破血行气，此配伍见于某某教材。"  # 「三棱/莪术/破血行气」若有出处则留
           )
    ctx = "热证、阴虚证患者服用寒凉药后，细胞内cAMP含量提高，cAMP/cGMP比值恢复正常。"
    new, info = enforce(ans, ctx, lex)
    print("核验后:", new)
    print("删减", info["n_dropped"], "句")
    for d in info["dropped"]:
        print("  -", d["text"][:60], "| 术语:", d["terms"])
