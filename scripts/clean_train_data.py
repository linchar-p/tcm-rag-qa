# -*- coding: utf-8 -*-
"""方向2：清洗训练数据里的「教材编写/出版/课程设置」元信息噪声。

规则（可复现、偏保守，宁可少删不误删）：
  剔除 = 问题的疑问焦点是教材/出版/课程/教育体系这类「元信息组织方式」
       且 不属于医学知识例外（医学史地位、方法/成分分类、课程内容、配伍方法）。
  参考答案仅用于人工核对报告，不参与剔除判定（避免用答案标签泄漏清洗）。

输入 : data/train_rag_r3_fast.jsonl (1200 条)
输出 : data/train_rag_r3_fast_clean.jsonl (清洗后)
       outputs/exp50/clean_train_report.json (逐条剔除清单 + 统计)

运行 : ./venv/Scripts/python.exe scripts/clean_train_data.py
"""
import json, os, re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "data", "train_rag_r3_fast.jsonl")
DST = os.path.join(BASE, "data", "train_rag_r3_fast_clean.jsonl")
REPORT = os.path.join(BASE, "outputs", "exp50", "clean_train_report.json")

# 疑问焦点=教材编写/出版/课程设置的组织方式（元信息，非医学知识本身）
META_FOCUS = re.compile(
    r"规划教材|‘十四五’|'十四五'|"
    r"教材.{0,14}(优化|编写|措施|设置|强化中医思维|特色栏目|教学目的|教学理念|"
    r"知识结构|在中医药教育|扮演什么角色|在教材中|中【|采用歌诀)|"
    r"编写思想|编写时|编写中|编写依据|"
    r"哪家出版社|出版社出版|整理出版|评注本|"
    r"课程设置|核心课程|必修教材|教育体系|中药教育|教育中|"
    r"该教材版本|标注有特殊重要性的课程|建设规划依据"
)
# 医学知识例外：即便命中元信息词，问的仍是实打实的医学知识，保留
MED_KEEP = re.compile(
    r"发展史|怎样的地位|什么地位|"          # 《脉经》《新修本草》等医学史地位
    r"属于哪一类新兴研究方法|属于哪一类活性成分|"  # PK-PD 方法、多糖成分
    r"主要研究内容|除了君臣佐使"             # 课程内容、方剂配伍方法
)


def should_drop(q):
    return bool(META_FOCUS.search(q)) and not bool(MED_KEEP.search(q))


def main():
    rows = [json.loads(l) for l in open(SRC, encoding="utf-8") if l.strip()]
    kept, dropped = [], []
    for i, r in enumerate(rows, 1):
        q = r.get("_q", r.get("instruction", ""))
        if should_drop(q):
            dropped.append({"line": i, "q": q,
                            "answer_head": r.get("output", "")[:80]})
        else:
            kept.append(r)
    with open(DST, "w", encoding="utf-8") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    report = {
        "source": "data/train_rag_r3_fast.jsonl",
        "n_total": len(rows),
        "n_kept": len(kept),
        "n_dropped": len(dropped),
        "drop_rate": round(len(dropped) / max(len(rows), 1), 4),
        "rule": {
            "META_FOCUS": META_FOCUS.pattern,
            "MED_KEEP": MED_KEEP.pattern,
            "note": "剔除疑问焦点为教材编写/出版/课程/教育体系元信息的样本；"
                    "医学史地位、方法/成分分类、课程内容、配伍方法等真医学题保留。",
        },
        "dropped": dropped,
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    json.dump(report, open(REPORT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("原始 %d 条 -> 保留 %d 条，剔除 %d 条 (%.1f%%)" %
          (len(rows), len(kept), len(dropped), 100 * report["drop_rate"]))
    print("\n=== 剔除清单（供人工核对）===")
    for d in dropped:
        print("  L%-4d %s" % (d["line"], d["q"][:66]))
    print("\n清洗数据:", DST)
    print("核对报告:", REPORT)


if __name__ == "__main__":
    main()
