# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/build_syndrome_kb.py
# 作用：把知识库中「证名—主症—次症—舌脉—常见病—鉴别—出处」这类结构化辨证段落，
#       抽成机器可用的证型表 data/syndrome_kb.json。
#       只做抽取，不改写原文；每条都带 chunk_id，可在网页里点回原文核对。
# 运行（在 Windows 终端敲，不要在这里敲）：
#   D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/build_syndrome_kb.py
#
# 为什么要做这一步：
#   知识库里的教材原文本来就是按「主症/次症/舌脉/辨证要点」写的，只是散落在 68,868 个
#   文本块里、被人当成普通段落。把这几栏抽出来，系统才能回答「凭什么说是这个证」
#   ——命中了哪几条主症、缺哪条舌脉、原文在哪一块。
import json, os, re, collections

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "data", "kb_chunks.jsonl")
OUT = os.path.join(BASE, "data", "syndrome_kb.json")

# ---------- 锚点：一个证型段落的开头 ----------
ANCHOR_A = re.compile(r"辨\s*([\u4e00-\u9fa5]{1,9}?证)")          # 「辨风邪侵表证」
DEF = re.compile(r"([\u4e00-\u9fa5]{2,9}证)是指")
ANCHOR_B = re.compile(r"([\u4e00-\u9fa5]{1,9}?证)\s*诊断依据")      # 「风邪侵表证诊断依据」

MAIN = re.compile(r"主症(?:表现)?(?:为|是)[：:]?(.{2,90}?)[。；]")
SUB = re.compile(r"次症(?:表现)?(?:为|是)[：:]?(.{2,160}?)[。；]")
# 舌脉只取「舌…，脉…」这一小段，避免把中间夹杂的症状一起吞进来
TP = re.compile(r"(舌[^。；，]{0,16})[，、]\s*(脉[^。；，]{2,16})")
TP3 = re.compile(r"(舌[^。；，]{2,20})[。；]")
USE = re.compile(r"常用于对?(.{2,70}?)(?:等?病)?的辨证")
DIFF = re.compile(r"应与(.{2,40}?)相?鉴别")
DISEASE2 = re.compile(r"(?:多见于|常见于|多发于)(.{2,40}?)[。；，]")
REQ = re.compile(r"辨证要点[：:](.{2,90}?)[。；]")
# 变体：教材式「一、辨表证 …【临床表现】…【辨证要点】」
CLIN = re.compile(r"(?:临床)?表现】(.{2,160}?)[。；]")

BAD_IN_NAME = ("常见", "一种", "方法", "要点", "候", "的", "辨证", "鉴别",
               "诊断", "表现", "意义", "原则", "内容", "概念", "特点")
BAD_HEAD = ("证", "为", "以", "应", "和", "或", "及", "此", "该", "本", "其", "如",
            "见", "有", "无", "不", "可", "能", "多", "少", "常", "凡", "从",
            "在", "与", "属", "即", "又", "再", "并", "则", "而", "被", "把")


def clean_text(s):
    """去掉 OCR 噪声：多余空格、问号、编号残片。"""
    s = re.sub(r"[\?？]", "", s or "")
    s = re.sub(r"[一二三四五六七八九十]+、", "", s)
    s = re.sub(r"\s+", "", s)
    return s.strip("，、；：。")


def tidy_name(n):
    """「辨表证表证是指」这类双栏 OCR 粘连，去掉前缀并把重复的一半折叠掉。"""
    n = n or ""
    if "辨" in n:                       # 「眼疳证辨眼疳证」这类粘连，取最后一段
        n = n.split("辨")[-1]
    n = re.sub(r"^(?:辨|论|附|因此|故|而|则|即|属|是)", "", n)
    half = len(n) // 2
    while half >= 2 and n[:half] == n[half:]:
        n = n[:half]
        half = len(n) // 2
    return n


def valid_name(n):
    if not n or not n.endswith("证") or not (2 <= len(n) <= 9):
        return False
    if any(b in n for b in BAD_IN_NAME):
        return False
    if n[0] in BAD_HEAD:
        return False
    return True


BAD_DIS = ("人", "之", "及", "如", "尤其", "季节", "阶段", "多种", "慢性",
           "后期", "初起", "等", "病证", "疾病")


def valid_disease(d):
    """病名只保留干净的中医病名，去掉「体虚之人」「初起阶段」这类叙述。"""
    return 2 <= len(d) <= 6 and not any(b in d for b in BAD_DIS)


def split_atoms(s):
    """把「发热恶风，汗出」切成 [发热恶风, 汗出]。"""
    s = clean_text(s)
    if not s:
        return []
    parts = re.split(r"[，,、；;]", s)
    out = []
    for p in parts:
        p = re.sub(r"^(?:兼见|或见|可见|以及|及|或|症见|伴有)", "", p)
        p = p.strip("。；，、 ")
        if 2 <= len(p) <= 14:
            out.append(p)
        elif len(p) > 14:                      # 过长说明粘连，按「及/或」再切一次
            for q in re.split(r"[及或]", p):
                q = q.strip("。；，、 ")
                if 2 <= len(q) <= 14:
                    out.append(q)
    seen, uniq = set(), []
    for p in out:
        if p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def anchors_of(text):
    """返回 [(pos, name)]，按出现位置排序。
    优先用「X证是指…所表现的证候」这种定义句做锚点：这本书是双栏 OCR，
    「辨X证」小标题常被排到上一证的段落中间，不能当记录起点；
    没有定义句时才退回「辨X证」「X证诊断依据」。"""
    hits = [(m.start(), tidy_name(m.group(1))) for m in DEF.finditer(text)]
    if not hits:
        for rx in (ANCHOR_A, ANCHOR_B):
            hits.extend((m.start(), tidy_name(m.group(1))) for m in rx.finditer(text))
    hits.sort()
    merged, last = [], None
    for pos, name in hits:
        if not valid_name(name):
            continue
        # 「辨X证　　X证诊断依据」是同一处的两种写法，同名且相邻就合并；
        # 相邻但不同名（如「辨肝气犯胃证十二、辨寒犯肝胃证」）必须都保留
        if last and name == last[1] and pos - last[0] < 14:
            continue
        merged.append((pos, name))
        last = (pos, name)
    return merged


def parse_chunk(chunk):
    # OCR 文本里常有「辨 表 证」这种被空格切开的标题，先做中文间的空格归一
    text = re.sub(r"(?<=[\u4e00-\u9fa5])[\s\u3000]+(?=[\u4e00-\u9fa5])", "",
                  chunk["text"])
    ans = anchors_of(text)
    if not ans:
        # 兜底：全篇只有一个「主症表现为」，用句首 40 字内的证名
        m = MAIN.search(text)
        if not m:
            return []
        pre = text[max(0, m.start() - 60):m.start()]
        names = [n for n in ANCHOR_A.findall(pre) if valid_name(n)]
        if not names:
            return []
        ans = [(0, names[-1])]

    out = []
    for i, (pos, name) in enumerate(ans):
        seg = text[pos:(ans[i + 1][0] if i + 1 < len(ans) else len(text))]
        m = MAIN.search(seg)
        if m:
            # 「主症…次症…」常常连写，主症要截到「次症」之前
            main_txt = re.split(r"次症", m.group(1))[0]
            main = split_atoms(main_txt)
        else:
            main = []
        sm = SUB.search(seg)
        sub = split_atoms(sm.group(1)) if sm else []
        tm, tm3 = TP.search(seg), TP3.search(seg)
        if tm:
            tp = split_atoms(tm.group(1)) + split_atoms(tm.group(2))
        elif tm3:
            tp = split_atoms(tm3.group(1))
        else:
            tp = []
        if not main:                            # 教材式变体：用【临床表现】
            cm = CLIN.search(seg)
            if cm:
                main = split_atoms(cm.group(1))
        if not tp:
            # 双栏 OCR 会把舌脉挤到相邻位置，在本条附近补找一次
            near = text[max(0, pos - 80):pos + 420]
            nt = TP.search(near) or TP3.search(near)
            if nt:
                tp = (split_atoms(nt.group(1)) + split_atoms(nt.group(2))
                      if nt.re is TP else split_atoms(nt.group(1)))
        if not main:
            continue
        # 教材式「临床表现」里常把舌脉写在症状后面，这里把它们挪进舌脉栏
        moved = [a for a in main if a.startswith(("舌", "脉")) or "苔" in a]
        if moved:
            main = [a for a in main if a not in moved]
            tp = moved + tp
        um, dm, rm = USE.search(seg), DIFF.search(seg), REQ.search(seg)
        d2 = DISEASE2.search(seg)
        diseases = split_atoms(um.group(1)) if um else []
        if d2:
            for d in split_atoms(d2.group(1)):
                if d not in diseases:
                    diseases.append(d)
        out.append({
            "name": name,
            "main": main[:8],
            "sub": sub[:10],
            "tp": list(dict.fromkeys(tp))[:6],
            "diseases": diseases[:6],
            "diff": split_atoms(dm.group(1).replace("等", "")) if dm else [],
            "require": clean_text(rm.group(1)) if rm else "",
            "chunk_id": chunk["id"],
            "source": chunk["source"],
            "title": chunk["title"],
        })
    return out


def score_entry(e):
    """同一证名可能有多次抽取，取字段最全的那条。"""
    return (len(e["main"]) * 3 + len(e["sub"]) * 2 + len(e["tp"]) * 3
            + (2 if e["diseases"] else 0) + (1 if e["diff"] else 0)
            + (1 if e["require"] else 0))


# ---------- 第二类来源：临床诊疗指南的「（二）证候诊断 1.证名 主症：… 舌脉：…」 ----------
GUIDE_SEC = re.compile(r"证候诊断")
GUIDE_ITEM = re.compile(r"(\d{1,2})\s*[\.、．]\s*([\u4e00-\u9fa5]{2,10})")
GUIDE_TP = re.compile(r"舌脉[：:](.{2,60}?)(?:。|；|$)")
GUIDE_DIS = re.compile(r"以([\u4e00-\u9fa5]{2,6})为主症")


def parse_guide(chunk):
    """指南类条目：证名不带「证」字，主症用「主症：」引导，疾病名藏在「以X为主症」。"""
    text = re.sub(r"(?<=[\u4e00-\u9fa5])[\s\u3000]+(?=[\u4e00-\u9fa5])", "",
                  chunk["text"])
    sec = GUIDE_SEC.search(text)
    if not sec:
        return []
    body = text[sec.end():]
    items = list(GUIDE_ITEM.finditer(body))
    if not items:
        return []
    dis = GUIDE_DIS.search(text)
    diseases = [dis.group(1)] if dis else []
    out = []
    for i, m in enumerate(items):
        seg = body[m.end():(items[i + 1].start() if i + 1 < len(items) else len(body))]
        seg = re.split(r"【", seg)[0]                     # 到下一个栏目就停
        tp_m = GUIDE_TP.search(seg)
        tp = split_atoms(tp_m.group(1)) if tp_m else []
        sym = seg[:tp_m.start()] if tp_m else seg
        sym = re.sub(r"^主症[：:]", "", sym)
        main = split_atoms(sym)
        if not main:
            continue
        name = re.sub(r"(主症|舌脉|症状)$", "", m.group(2))
        if not name.endswith("证"):
            name += "证"
        if not valid_name(name):
            continue
        out.append({
            "name": name, "main": main[:8], "sub": [], "tp": tp[:6],
            "diseases": diseases[:4], "diff": [], "require": "",
            "chunk_id": chunk["id"], "source": chunk["source"],
            "title": chunk["title"],
        })
    return out


def main():
    chunks = [json.loads(l) for l in open(SRC, encoding="utf-8")]
    raw = []
    for c in chunks:
        if "证" not in c["text"]:
            continue
        raw.extend(parse_chunk(c))
        raw.extend(parse_guide(c))

    best, all_dis = {}, {}
    for e in raw:
        k = e["name"]
        for d in filter(valid_disease, e["diseases"]):
            all_dis.setdefault(k, [])
            if d not in all_dis[k]:
                all_dis[k].append(d)
        if k not in best or score_entry(e) > score_entry(best[k]):
            best[k] = e
    for k, e in best.items():                      # 同名证型的不同出处，病名合并
        merged = [d for d in dict.fromkeys(e["diseases"] + all_dis.get(k, []))
                  if valid_disease(d)][:8]
        e["diseases"] = merged

    # 至少要有一条主症 + 一条舌脉，才算「可用于鉴别」的条目
    usable = {k: v for k, v in best.items()
              if v["main"] and (v["tp"] or v["sub"])}
    rows = sorted(usable.values(), key=lambda x: (-score_entry(x), x["name"]))

    out = {
        "built_from": "data/kb_chunks.jsonl",
        "n_chunks": len(chunks),
        "n_raw": len(raw),
        "n_dedup": len(best),
        "n_usable": len(rows),
        "n_with_diseases": sum(1 for r in rows if r["diseases"]),
        "n_with_tp": sum(1 for r in rows if r["tp"]),
        "entries": rows,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"抽取记录 {len(raw)} 条 → 去重 {len(best)} 个证名 → 可用 {len(rows)} 条")
    print(f"其中有舌脉 {out['n_with_tp']} 条，有常见病 {out['n_with_diseases']} 条")
    print(f"来源分布：{collections.Counter(r['title'][:18] for r in rows).most_common(6)}")
    print("\n抽样 8 条：")
    for r in rows[:8]:
        print(f"- {r['name']} | 主症 {r['main']} | 次症 {r['sub'][:4]} | 舌脉 {r['tp']}"
              f" | 常见病 {r['diseases'][:4]} | 出处 {r['chunk_id']}")


if __name__ == "__main__":
    main()
