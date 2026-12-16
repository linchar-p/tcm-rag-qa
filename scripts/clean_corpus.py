# -*- coding: utf-8 -*-
"""资料语料清洗与统一格式化。

输入：data/kb_chunks.jsonl（旧版 68,868 块）+ D:\\中医药资料 原始 txt
输出：data/kb_chunks_clean.jsonl（统一字段、可读、可检索）
      data/corpus_clean_stats.json
      outputs/corpus_clean/clean_report.json

统一字段：chunk_id / source / title / section / text / n_chars / term_density / rep4
"""
import ftfy
import hashlib
import json
import os
import re
import sys
import zhconv
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
from build_corpus_v2 import make_chunks

DATA = os.path.join(BASE, "data")
OUTDIR = os.path.join(BASE, "outputs", "corpus_clean")
USER_ROOT = r"D:\中医药资料"
os.makedirs(OUTDIR, exist_ok=True)

MOJI_RE = re.compile(r"[\ufffd]")
COLLOQUIAL = ["大家", "你们", "咱们", "各位", "对不对", "对吧", "好不好", "听我", "我告诉",
              "这边", "这个东西", "跟大家", "看一下", "知道吧", "是不是啊"]
NARRATIVE = ["今天", "昨天", "心情", "朋友", "上网", "视频", "婚礼", "手机", "电脑", "新闻", "后来我"]
REPEAT_RE = re.compile(r"([\u4e00-\u9fa5]{2,12}?)\1{2,}")
PUNCT_RE = re.compile(r"([，。！？；：、])\1+")
NOISE_LINE_RE = re.compile(r"^[\d\s\W_－—=＝·•*#]+$")


# ---------- 1. 补救 user_txt：按正确编码重读 ----------
def rescue_user_txt():
    """旧版把 GB18030 当 UTF-8 读，5096 块大面积乱码；这里按正确编码重抽。"""
    import pathlib
    skip = {"jieba_tcm", "精彩的人紀班學的診療案例（持續更新中）"}  # 词典/诊疗日志，非知识正文
    fixed = []
    for p in pathlib.Path(USER_ROOT).rglob("*.txt"):
        title = p.stem
        if title in skip:
            continue
        raw = p.read_bytes()
        text = None
        for enc in ("utf-8", "gb18030"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            text = raw.decode("gb18030", errors="replace")
        # 去掉文件头的版权/免责声明行
        lines = [ln.strip() for ln in text.splitlines()]
        lines = [ln for ln in lines if ln and "24小时内删除" not in ln and "仅供网络测试" not in ln]
        text = "\n".join(lines)
        fixed.extend({"source": "user_txt", "title": title, "text": c["text"]}
                     for c in make_chunks([("user_txt", title, text)]))
    return fixed


# ---------- 2. 清洗 ----------
def normalize(text):
    t = ftfy.fix_text(text or "")
    t = "".join(ch for ch in t if ch != "\ufffd" and (ch >= " " or ch == "\n"))
    t = zhconv.convert(t, "zh-hans")          # 繁体统一为简体，与术语表/参考答案同口径
    t = re.sub(r"[ \t\r\f\v]+", "", t)        # 中文正文不需要空白分隔，保留换行供噪声行过滤
    t = REPEAT_RE.sub(r"\1", t)               # 折叠连续重复短语（PDF 抽取常见）
    t = PUNCT_RE.sub(r"\1", t)                # 折叠重复标点
    lines = []
    for ln in t.split("\n"):
        ln = ln.strip()
        if len(ln) < 4 or NOISE_LINE_RE.match(ln):
            continue
        if len(E.chars(ln)) / max(len(ln), 1) < 0.45:   # 非中文噪声行
            continue
        lines.append(ln)
    return "\n".join(lines).strip()


# ---------- 3. 术语自动机 ----------
def build_term_automaton():
    import ahocorasick
    lex = json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8"))
    A = ahocorasick.Automaton()
    for term in lex:
        if len(term) >= 2:
            A.add_word(term, term)
    A.make_automaton()
    return A


def term_density(text, A):
    if not text:
        return 0.0
    hits = {v for _, v in A.iter(text)}
    return round(100 * len(hits) / max(len(E.chars(text)), 1), 3)


def fingerprint(text):
    """廉价近似指纹：5 个等距 6-gram 的有序集合，用于跨来源近似去重。"""
    t = E.chars(text)
    if len(t) < 12:
        return hashlib.md5(t.encode()).hexdigest()
    step = max(1, (len(t) - 6) // 5)
    grams = [t[i:i + 6] for i in range(0, len(t) - 5, step)][:5]
    return hashlib.md5("|".join(grams).encode()).hexdigest()


# ---------- 4. 主流程 ----------
def main():
    raw = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
    rescued = rescue_user_txt()
    # 用重抽的 user_txt 替换旧块
    raw = [c for c in raw if c.get("source") != "user_txt"] + rescued
    print(f"输入块 {len(raw)}（其中 user_txt 重抽 {len(rescued)}）", flush=True)

    A = build_term_automaton()
    dropped = Counter()
    kept = []
    seen_exact, seen_fp = set(), set()

    before_rep, before_density = [], []
    for c in raw:
        old = c.get("text", "") or ""
        before_rep.append(E.repetition_ratio(old, 4))
        bd = term_density(old, A)
        before_density.append(bd)
        t = normalize(old)
        n = len(E.chars(t))
        if n < 40:
            dropped["too_short"] += 1
            continue
        rep = E.repetition_ratio(t, 4)
        if rep > 0.12:
            dropped["repetition"] += 1
            continue
        if MOJI_RE.search(t):
            dropped["mojibake"] += 1
            continue
        col = sum(t.count(k) for k in COLLOQUIAL) / max(n, 1) * 100
        if col > 0.25:
            dropped["colloquial"] += 1
            continue
        nar = sum(t.count(k) for k in NARRATIVE) / max(n, 1) * 100
        if nar > 0.05:
            dropped["narrative"] += 1
            continue
        d = term_density(t, A)
        if d < 1.2:
            dropped["low_term_density"] += 1
            continue
        h = hashlib.md5(t.encode()).hexdigest()
        if h in seen_exact:
            dropped["exact_dup"] += 1
            continue
        fp = fingerprint(t)
        if fp in seen_fp:
            dropped["near_dup"] += 1
            continue
        seen_exact.add(h)
        seen_fp.add(fp)
        kept.append({"source": c.get("source", "?"), "title": c.get("title", ""),
                     "section": "", "text": t, "n_chars": n,
                     "term_density": d, "rep4": rep})

    print(f"清洗后保留 {len(kept)} 块；剔除 {dict(dropped)}", flush=True)

    # ---------- 5. 重切块：同文档相邻块合并到 240–420 字，按句读断句 ----------
    merged = []
    buffers = {}
    order = []

    def flush(key):
        buf = buffers.get(key) or []
        s = "".join(buf).strip()
        buffers[key] = []
        if not s:
            return
        s = PUNCT_RE.sub(r"\1", REPEAT_RE.sub(r"\1", s))   # 合并后二次去复读
        parts = []
        for seg in re.split(r"(?<=[。；！？])", s):
            while len(seg) > 420:                            # 超长单句硬切，避免上下文过长
                parts.append(seg[:420])
                seg = seg[420:]
            parts.append(seg)
        cur = ""
        for part in parts:
            if len(cur) + len(part) <= 420:
                cur += part
            else:
                if len(E.chars(cur)) >= 60:
                    merged.append((key[0], key[1], cur))
                cur = part
        if len(E.chars(cur)) >= 60:
            merged.append((key[0], key[1], cur))

    for c in kept:
        key = (c["source"], c["title"])
        if key not in buffers:
            buffers[key] = []
            order.append(key)
        buffers[key].append(c["text"])
        if sum(len(x) for x in buffers[key]) >= 320:
            flush(key)
    for key in order:
        flush(key)

    final = []
    for i, (src, title, text) in enumerate(merged):
        t = text.strip()
        if len(E.chars(t)) < 60:
            continue
        final.append({
            "chunk_id": f"cl{i:07d}",
            "source": src,
            "title": title,
            "section": "",
            "text": t,
            "n_chars": len(E.chars(t)),
            "term_density": term_density(t, A),
            "rep4": E.repetition_ratio(t, 4),
        })

    with open(os.path.join(DATA, "kb_chunks_clean.jsonl"), "w", encoding="utf-8") as f:
        for r in final:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    by_src = Counter(r["source"] for r in final)
    report = {
        "input_chunks_before": len(E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))),
        "input_chunks_after_txt_rescue": len(raw),
        "rescued_user_txt_chunks": len(rescued),
        "dropped": dict(dropped),
        "kept_before_rechunk": len(kept),
        "final_chunks": len(final),
        "final_chars": sum(r["n_chars"] for r in final),
        "by_source": dict(by_src),
        "avg_rep4_before": round(sum(before_rep) / max(len(before_rep), 1), 4),
        "avg_rep4_after": round(sum(r["rep4"] for r in final) / max(len(final), 1), 4),
        "avg_term_density_before": round(sum(before_density) / max(len(before_density), 1), 3),
        "avg_term_density_after": round(sum(r["term_density"] for r in final) / max(len(final), 1), 3),
        "schema": ["chunk_id", "source", "title", "section", "text", "n_chars", "term_density", "rep4"],
    }
    with open(os.path.join(OUTDIR, "clean_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with open(os.path.join(DATA, "corpus_clean_stats.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
