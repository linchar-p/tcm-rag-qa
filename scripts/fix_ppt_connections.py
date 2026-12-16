# 修正 PPT 连接条与路线图表述，使逻辑上下关联自洽
# 依据 p12 路线表权威五步：①混合检索 ②重排 ③reverse打包 ④查询侧改写/扩展/分类 ⑤生成器重训抗噪
from pptx import Presentation

PATH = r'C:\Users\24706\Desktop\文献精读与改进方案_完整版_2026-11-02.pptx'
prs = Presentation(PATH)

targets = {
    99: ("↓ 下三页用自有数据实测：p13 验证①混合检索；p14 落地 Survey 推荐的「上下文策展（Recomp 抽取压缩）」作为检索侧第①③步的配套；"
         "p15 揭示⑤生成器重训抗噪要解决的「不敢拒答」短板。　灵感来源：①②③ Wang；上下文策展 Survey·Recomp；鲁棒性 Survey 四能力"),
    20: ("↑ 采纳 Survey 推荐的「上下文策展（Recomp 抽取压缩）」—— 作为检索侧第①③步的配套：压噪声、提信噪比，且不改写原文（保中医药术语完整）。"
         "　数据来源：outputs/exp_survey/expD_context_curation.json（358 题）"),
    64: ("↑ 实测指向路线图第⑤步「生成器重训抗噪」的必要性 —— 揭示「不敢拒答」短板，正是第⑤步要解决的；噪声/反事实扰动下系统未照抄错误信息，抗扰动达标。"
         "　数据来源：outputs/exp_survey/gen_cf_*.jsonl（358 题 + 反事实 157 题）"),
    122: ("← 路线图第①步（混合检索）已由 p13 实验验证；上下文策展（p14）作为检索侧配套已实测；鲁棒性揭示的拒答短板（p15）指向第⑤步。"
          "验收标准沿用同一套 358+800 题回归，每步完成后重测。"),
    147: ("↑ 检索侧 v2 实测：与 p13 混合检索结论互补 —— 此处汇总 v1→v2 全链路增益，重排收益在 v2 对比中直接可见。"),
    239: ("↑ 路线图第①步（混合检索）已由 p13 实验验证；第②③步（重排、reverse 打包）已在 v2 pipeline 实现（重排收益见 p18 对比）；"
          "第④步查询侧改写/扩展为下一步优先项（UniRAG 思路，轻量提示词实现，不需额外模型）；"
          "第⑤步生成器重训抗噪为治本项，p15 揭示的「不敢拒答」短板正需它解决。"),
}

by_id = {}
for slide in prs.slides:
    for sh in slide.shapes:
        if sh.shape_id is not None:
            by_id[sh.shape_id] = sh

for sid, new_text in targets.items():
    sh = by_id.get(sid)
    if sh is None or not sh.has_text_frame:
        print(f"  [跳过] 未找到 shape {sid}")
        continue
    tf = sh.text_frame
    if tf.paragraphs and tf.paragraphs[0].runs:
        for p in list(tf.paragraphs)[1:]:
            p._p.getparent().remove(p._p)
        first_run = tf.paragraphs[0].runs[0]
        for r in list(tf.paragraphs[0].runs)[1:]:
            r._r.getparent().remove(r._r)
        first_run.text = new_text
    else:
        tf.text = new_text
    print(f"  [已改] shape {sid}: {new_text[:46]}...")

prs.save(PATH)
print("保存完成。")
