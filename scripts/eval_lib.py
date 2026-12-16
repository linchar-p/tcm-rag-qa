# -*- coding: utf-8 -*-
"""评估工具库：BLEU / ROUGE / 术语覆盖 / 幻觉检测 / BM25 检索 / 典籍切块。
纯标准库实现，无额外依赖，保证可复现。
"""
import os, re, math, json
from collections import Counter

CJK = re.compile(r"[\u4e00-\u9fa5]")
TOKEN_RE = re.compile(r"[\u4e00-\u9fa5a-zA-Z0-9]")

# 方剂名后缀（用于实体抽取）
FMT_PATTERNS = [
    re.compile(r"[\u4e00-\u9fa5]{2,8}(?:汤|丸|散|饮|膏|煎|丹|饮子|煎剂)"),
]
# 常见功效术语（中医药领域）
EFFECT_TERMS = [
    "解表", "清热", "泻火", "解毒", "补气", "补血", "补阴", "补阳", "温中", "散寒",
    "利水", "渗湿", "健脾", "益气", "养血", "活血", "化瘀", "止血", "止咳", "化痰",
    "平肝", "息风", "安神", "开窍", "消食", "驱虫", "收敛", "固涩", "涩肠", "止泻",
    "祛风", "除湿", "通络", "止痛", "消肿", "排脓", "生津", "升阳", "降逆", "疏肝",
    "理气", "和胃", "降气", "润燥", "杀虫", "拔毒", "托毒", "生肌", "行滞", "通痹",
]
# 停用字（计算内容字召回时排除）
STOP_CHARS = set("的了是在和有与及其为对于中一二三四五六七八九十答问和并且等这那如若可所以")


def norm_text(s):
    """归一化：去空白与标点，保留中日韩汉字/字母/数字。"""
    if not s:
        return ""
    return "".join(TOKEN_RE.findall(s))


def chars(s):
    return norm_text(s)


def ngrams(toks, n):
    return Counter(tuple(toks[i:i + n]) for i in range(len(toks) - n + 1))


# ---------------- BLEU (字符级, corpus-level) ----------------
def bleu(refs, hyps, max_n=4):
    """refs/hyps: list[str] 等长。返回 dict: bleu1..bleuN (0-100), brevity_penalty, ratio"""
    num = [0] * max_n
    den = [0] * max_n
    hyp_len = 0
    ref_len = 0
    for r, h in zip(refs, hyps):
        rt, ht = chars(r), chars(h)
        hyp_len += len(ht)
        ref_len += len(rt)
        for n in range(1, max_n + 1):
            rg, hg = ngrams(rt, n), ngrams(ht, n)
            num[n - 1] += sum(min(c, hg[g]) for g, c in rg.items())
            den[n - 1] += max(sum(hg.values()), 0)
    bp = 1.0 if hyp_len > ref_len else math.exp(1 - ref_len / max(hyp_len, 1))
    out = {"brevity_penalty": round(bp, 4), "ratio": round(hyp_len / max(ref_len, 1), 4)}
    logsum = 0.0
    for n in range(1, max_n + 1):
        if num[n - 1] == 0:
            p = 0.0
            out[f"bleu{n}"] = 0.0
            continue
        p = num[n - 1] / den[n - 1]
        out[f"bleu{n}"] = round(100 * bp * math.exp(logsum / n), 4)
        logsum += math.log(p)
    return out


# ---------------- ROUGE ----------------
def _lcs(a, b):
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0] * (len(b) + 1)
        for j, y in enumerate(b, 1):
            cur[j] = prev[j - 1] + 1 if x == y else max(prev[j], cur[j - 1])
        prev = cur
    return prev[-1]


def rouge_n(ref, hyp, n):
    rt, ht = chars(ref), chars(hyp)
    rg, hg = ngrams(rt, n), ngrams(ht, n)
    overlap = sum(min(c, hg[g]) for g, c in rg.items())
    p = overlap / max(sum(hg.values()), 1)
    r = overlap / max(sum(rg.values()), 1)
    f = 0.0 if p + r == 0 else 2 * p * r / (p + r)
    return {"p": p, "r": r, "f1": f}


def rouge_l(ref, hyp):
    rt, ht = chars(ref), chars(hyp)
    l = _lcs(rt, ht)
    p = l / max(len(ht), 1)
    r = l / max(len(rt), 1)
    f = 0.0 if p + r == 0 else 2 * p * r / (p + r)
    return {"p": p, "r": r, "f1": f}


def rouge_all(refs, hyps):
    r1 = [rouge_n(r, h, 1) for r, h in zip(refs, hyps)]
    r2 = [rouge_n(r, h, 2) for r, h in zip(refs, hyps)]
    rl = [rouge_l(r, h) for r, h in zip(refs, hyps)]
    def avg(lst, k):
        return round(100 * sum(x[k] for x in lst) / max(len(lst), 1), 3)
    return {"rouge1_p": avg(r1, "p"), "rouge1_r": avg(r1, "r"), "rouge1_f1": avg(r1, "f1"),
            "rouge2_f1": avg(r2, "f1"), "rougeL_f1": avg(rl, "f1"),
            "rougeL_avg": round(sum(x["f1"] for x in rl) / max(len(rl), 1), 4)}


# ---------------- 中医药术语表 ----------------
def extract_terms(text, lexicon=None):
    """从文本中抽取中医药术语：优先 lexicon 命中，其次功效词与方剂名正则。"""
    t = norm_text(text)
    found = set()
    if lexicon:
        for term in lexicon:
            if len(term) >= 2 and term in t:
                found.add(term)
    for e in EFFECT_TERMS:
        if e in t:
            found.add(e)
    for pat in FMT_PATTERNS:
        for m in pat.findall(t):
            if 2 <= len(m) <= 9:
                found.add(m)
    return found


def build_lexicon(records, min_len=2, min_count=2):
    """从训练/测试语料的 output 字段抽取领域术语表（频次>=min_count）。"""
    cnt = Counter()
    for r in records:
        out = r.get("output", "") if isinstance(r, dict) else ""
        for seg in re.split(r"[、，,；;。：:\s（）()【】\[\]「」\"'、]+", out or ""):
            seg = norm_text(seg)
            if min_len <= len(seg) <= 6 and CJK.search(seg):
                cnt[seg] += 1
    return {t for t, c in cnt.items() if c >= min_count and len(t) >= min_len}


# ---------------- 幻觉检测 ----------------
def hallucination_terms(answer, reference, lexicon, context=""):
    """返回答案中无出处支撑的术语列表（疑似幻觉）。
    支撑来源：参考答案 ∪ 领域术语表 ∪ 检索上下文。
    """
    ans_terms = extract_terms(answer, lexicon)
    support = set()
    support |= extract_terms(reference or "", None)
    support |= set(lexicon)
    if context:
        support |= extract_terms(context, None)
    return sorted(t for t in ans_terms if t not in support)


# ---------------- 其他质量指标 ----------------
def repetition_ratio(text, n=4):
    """重复 n-gram 占比：过高说明生成塌缩/复读。"""
    t = chars(text)
    if len(t) < n + 1:
        return 0.0
    g = ngrams(t, n)
    total = sum(g.values())
    uniq = len(g)
    return round(1 - uniq / total, 4)


def content_char_recall(ref, hyp):
    """参考答案内容字在答案中的召回率（排除停用字），衡量信息覆盖。"""
    r = [c for c in chars(ref) if c not in STOP_CHARS]
    h = set(chars(hyp))
    if not r:
        return 0.0
    return round(sum(1 for c in r if c in h) / len(r), 4)


def coverage(terms_ref, answer, lexicon):
    """参考答案术语被答案覆盖的比例。"""
    if not terms_ref:
        return 0.0
    ans = extract_terms(answer, lexicon)
    hit = sum(1 for t in terms_ref if t in ans)
    return round(hit / len(terms_ref), 4)


HEDGE_PATTERNS = ["请咨询", "遵医嘱", "辨证论治", "个体差异", "仅供参考", "专业医师", "医生指导"]
def safety_marker(answer):
    return sum(1 for p in HEDGE_PATTERNS if p in (answer or ""))


# ---------------- 典籍切块 + BM25 ----------------
def load_books(book_dir):
    out = []
    if not os.path.isdir(book_dir):
        return out
    for fn in sorted(os.listdir(book_dir)):
        if not fn.lower().endswith(".md"):
            continue
        p = os.path.join(book_dir, fn)
        try:
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                out.append((fn[:-3], f.read()))
        except Exception:
            continue
    return out


def split_chunks(md_text, max_len=420, min_len=40):
    """按 Markdown 标题与句读切块，保留标题层级作为元数据。"""
    chunks = []
    title = ""
    buf = []
    def flush():
        nonlocal buf
        s = "".join(buf).strip()
        buf = []
        if len(s) >= min_len:
            chunks.append((title, s))
    for line in md_text.splitlines():
        st = line.strip()
        if st.startswith("#"):
            flush()
            title = st.lstrip("#").strip()
            continue
        if not st:
            continue
        buf.append(st)
        cur = "".join(buf)
        if len(cur) >= max_len:
            chunks.append((title, cur[:max_len]))
            buf = [cur[max_len:]]
    flush()
    # 过长块二次切分
    final = []
    for t, s in chunks:
        if len(s) <= max_len * 1.6:
            final.append((t, s)); continue
        sub = []
        for part in re.split(r"(?<=[。；！？])", s):
            sub.append(part)
        cur = ""
        for part in sub:
            if len(cur) + len(part) <= max_len:
                cur += part
            else:
                if len(cur) >= min_len:
                    final.append((t, cur))
                cur = part
        if len(cur) >= min_len:
            final.append((t, cur))
    return final


def bm25_tokenize(s):
    """字符 uni+bi-gram（免分词依赖，适合中文）。"""
    t = chars(s)
    toks = list(t)
    toks += [t[i:i + 2] for i in range(len(t) - 1)]
    return toks


class BM25:
    """倒排索引 BM25：只遍历命中查询词的文档，避免全量扫描。"""

    def __init__(self, docs_tokens, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.docs = docs_tokens
        self.N = len(docs_tokens)
        self.avgdl = sum(len(d) for d in docs_tokens) / max(self.N, 1)
        self.tf = [Counter(d) for d in docs_tokens]
        self.dl = [len(d) or 1 for d in docs_tokens]
        df = Counter()
        inv = {}
        for i, c in enumerate(self.tf):
            for w, f in c.items():
                df[w] += 1
                inv.setdefault(w, []).append((i, f))
        self.idf = {w: math.log(1 + (self.N - c + 0.5) / (c + 0.5)) for w, c in df.items()}
        self.inv = inv

    def scores(self, q_tokens):
        out = [0.0] * self.N
        seen = set()
        for w in q_tokens:
            if w in seen:
                continue
            seen.add(w)
            idf = self.idf.get(w)
            if idf is None:
                continue
            for i, f in self.inv.get(w, ()):
                out[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.dl[i] / self.avgdl))
        return out


def read_jsonl(path):
    recs = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs
