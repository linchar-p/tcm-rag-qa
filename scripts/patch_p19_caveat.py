# 在 p19 进展页底部说明补充「查询分类探针」的诚实转折，使路线图与实测自洽
from pptx import Presentation

PATH = r'C:\Users\24706\Desktop\文献精读与改进方案_完整版_2026-11-02.pptx'
prs = Presentation(PATH)

new_text = ("↑ 路线图第①步（混合检索）已由 p13 实验验证；第②③步（重排、reverse 打包）已在 v2 pipeline 实现（重排收益见 p18 对比）；"
            "第④步查询侧改写/扩展为下一步优先项（UniRAG 思路，轻量提示词实现，不需额外模型）；"
            "第⑤步生成器重训抗噪为治本项，p15 揭示的「不敢拒答」短板正需它解决。"
            "　注：路线图第④步引用的「查询分类 +0.021」是 Wang 在英文域结论；我们探针测试（区分度 -0.018）显示其在中医知识密集型问答收益有限，故优先做改写/扩展而非分类跳过。")

by_id = {}
for slide in prs.slides:
    for sh in slide.shapes:
        if sh.shape_id is not None:
            by_id[sh.shape_id] = sh

sh = by_id.get(239)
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
print("[已改] shape 239 加查询分类探针转折")

prs.save(PATH)
print("保存完成。")
