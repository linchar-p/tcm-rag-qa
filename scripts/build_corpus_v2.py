# -*- coding: utf-8 -*-
"""语料与数据集构建 v2
把「用户自有资料 D:\\中医药资料」+「已下载的开源语料」统一加工成：
  data/kb_chunks.jsonl    知识库分块（RAG 检索文档）
  data/train_v2.jsonl     扩充训练集
  data/eval_gen.jsonl     生成质量评测集（带参考答案）
  data/eval_mcq.jsonl     选择题评测集（TCMQA）
  data/lexicon.json       中医药术语表
  data/data_stats.json    统计与来源说明
"""
import os, re, sys, json, glob, hashlib, random, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E
from doc_extract import extract_doc_text, clean_text

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
USER_ROOT = r"D:\中医药资料"
OPEN_ROOT = os.path.join(USER_ROOT, "开源补充")
random.seed(42)

# ---------------- 领域相关性判定 ----------------
STRONG_TCM = ["中医","中药","方剂","针灸","穴位","经络","舌诊","脉诊","辨证","证候","伤寒","本草",
 "脏腑","经方","君臣佐使","四气五味","归经","卫气营血","六经","八纲","病因","治法","配伍","宜忌",
 "煎服","丸剂","汤剂","膏方","推拿","艾灸","气虚","血虚","阴虚","阳虚","痰湿","湿热","血瘀","气滞",
 "解表","清热解毒","补气","补血","补阴","补阳","活血化瘀","化痰","安神","开窍","消食","收敛","固涩",
 "祛风","除湿","通络","消肿","生津","升阳","疏肝","理气","和胃","润燥","行气","止血","止咳","利水",
 "温阳","养阴","滋阴","清热燥湿","泻火解毒","固表止汗","托毒生肌","拔毒","驱虫","杀虫","养生",
 "食疗","气血津液","病因病机","治则治法","中药学","方剂学","中医诊断学","伤寒论","金匮要略",
 "黄帝内经","神农本草经","难经","针灸大成","温病","湿温","伏暑","大头瘟","癥瘕","痹证","痿证",
 "五运六气","子午流注","经络腧穴","中药处方","医案","临证","证候学","九气","体质辨识","治未病"]
BIO_OFFTOPIC = ["基因组","染色体","DNA","RNA","碱基","蛋白质合成","受体","酶活性","微生物","细菌",
 "病毒感染","解剖学","冈下肌","肌束","神经冲动","受孕","胚胎","脑卒中","骨折","CT","核磁",
 "药代动力学","安慰剂","疫苗","肿瘤分期","胰岛素","血压","心电图","病例对照","小鼠","大鼠"]
MARKER_CHARS = "、，,；;。：:！!？?\n"


def tcm_score(text):
    t = text
    hits = [k for k in STRONG_TCM if k in t]
    return len(hits), hits


def bio_score(text):
    return sum(1 for k in BIO_OFFTOPIC if k in text)


def is_tcm(rec_text, min_hits=2):
    s, _ = tcm_score(rec_text)
    if s < min_hits:
        return False
    b = bio_score(rec_text)
    if b >= 3 and s < 3:
        return False
    return True


def dedup_key(*parts):
    h = hashlib.md5("||".join(p or "" for p in parts).encode("utf-8", "ignore")).hexdigest()
    return h


# ---------------- 1. 用户自有资料 ----------------
def extract_user_corpus():
    """返回 [(source, title, text)]；结果缓存到 data/_cache_user_docs.jsonl 供快速重跑。"""
    cache = os.path.join(DATA, "_cache_user_docs.jsonl")
    if os.path.exists(cache):
        docs = []
        with open(cache, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    r = json.loads(line)
                    docs.append((r["source"], r["title"], r["text"]))
        print(f"  从缓存载入用户语料 {len(docs)} 篇")
        return docs
    docs = []
    n_doc_ok = n_doc_bad = 0
    for p in glob.glob(os.path.join(USER_ROOT, "**", "*.doc"), recursive=True):
        try:
            t = clean_text(extract_doc_text(p))
        except Exception:
            t = ""
        if len(t) > 80:
            n_doc_ok += 1
            docs.append(("user_doc", os.path.splitext(os.path.basename(p))[0], t))
        else:
            n_doc_bad += 1
    print(f"  .doc 提取成功 {n_doc_ok}，失败/无文本 {n_doc_bad}")

    from pypdf import PdfReader
    n_pdf = 0
    for p in glob.glob(os.path.join(USER_ROOT, "**", "*.pdf"), recursive=True) + \
             glob.glob(os.path.join(USER_ROOT, "**", "*.PDF"), recursive=True):
        try:
            rd = PdfReader(p)
            txt = []
            for pg in rd.pages:
                txt.append(pg.extract_text() or "")
            t = "\n".join(txt)
            if len(t.strip()) > 200:
                n_pdf += 1
                docs.append(("user_pdf", os.path.splitext(os.path.basename(p))[0], t))
        except Exception:
            pass
    print(f"  .pdf 有文本层并提取成功 {n_pdf}（其余为纯扫描件，需 OCR）")

    n_txt = 0
    for p in glob.glob(os.path.join(USER_ROOT, "**", "*.txt"), recursive=True):
        try:
            t = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        if len(t.strip()) > 100:
            n_txt += 1
            docs.append(("user_txt", os.path.splitext(os.path.basename(p))[0], t))
    print(f"  .txt 提取成功 {n_txt}")
    with open(cache, "w", encoding="utf-8") as f:
        for s, t, x in docs:
            f.write(json.dumps({"source": s, "title": t, "text": x}, ensure_ascii=False) + "\n")
    return docs


# ---------------- 2. 开源语料 ----------------
def load_tolerant_array(path, limit=None):
    """容错解析 JSON 数组（处理尾部截断）。使用指针避免 O(n^2) 字符串切片。"""
    dec = json.JSONDecoder()
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        buf = ""
        pos = 0
        eof = False
        while True:
            if not eof:
                chunk = f.read(1 << 24)
                if chunk:
                    buf += chunk
                else:
                    eof = True
            while True:
                i = buf.find("{", pos)
                if i == -1:
                    pos = len(buf)
                    break
                try:
                    obj, end = dec.raw_decode(buf, i)
                except Exception:
                    if eof:
                        pos = i + 1
                        continue
                    break          # 数据不全，等下一块
                out.append(obj)
                pos = end
                if limit and len(out) >= limit:
                    return out
            if eof:
                break
            if pos > (1 << 25):
                buf = buf[pos:]
                pos = 0
    return out


def load_zhongyi():
    out = []
    for name, md in E.load_books(os.path.join(OPEN_ROOT, "zhongyi-books", "books")):
        out.append(("zhongyi", name, md))
    return out


def load_shizhengpt(limit=20000):
    p = os.path.join(OPEN_ROOT, "ShizhenGPT-BookCorpus", "TCM_pretrain_book_corpus.json")
    if not os.path.exists(p):
        return []
    out = []
    for obj in load_tolerant_array(p, limit=limit):
        try:
            contents = obj.get("content") or []
            txt = "".join(c.get("text", "") for c in contents if isinstance(c, dict))
        except Exception:
            continue
        if 200 <= len(txt) <= 4000:
            out.append(("shizhengpt", obj.get("type", "book"), txt))
        if len(out) >= limit:
            break
    return out


def load_baize():
    recs = []
    d = os.path.join(OPEN_ROOT, "Baize-TCM-V3")
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        recs += load_tolerant_array(f)
    return recs


def load_tcmqa():
    import pandas as pd
    p = os.path.join(OPEN_ROOT, "TCMQA", "data", "qa", "train-00000-of-00001.parquet")
    return pd.read_parquet(p)


def load_tcm_instruction(limit=8000):
    p = os.path.join(OPEN_ROOT, "TCM-Instruction", "TCM_text_instruction.json")
    if not os.path.exists(p):
        return []
    recs = load_tolerant_array(p, limit=limit * 2)
    out = []
    for r in recs:
        ins = r.get("instruction") or ""
        inp = r.get("input") or ""
        outp = r.get("output") or ""
        if not (ins and outp):
            continue
        if not is_tcm(ins + " " + outp, min_hits=1):
            continue
        out.append({"instruction": ins, "input": inp, "output": outp})
        if len(out) >= limit:
            break
    return out


# ---------------- 3. 切块 ----------------
def make_chunks(docs, max_len=420, min_len=60):
    chunks = []
    for src, title, text in docs:
        # 先按空行/段落分，再按句读合并到目标长度
        paras = [p.strip() for p in re.split(r"\n{1,}", text) if p.strip()]
        cur, cur_len = [], 0
        sec = title
        def flush():
            nonlocal cur, cur_len
            s = "".join(cur).strip()
            cur, cur_len = [], 0
            if len(s) >= min_len:
                for i in range(0, len(s), max_len):
                    piece = s[i:i + max_len]
                    if len(piece) >= min_len:
                        chunks.append({"source": src, "title": sec, "text": piece})
        for p in paras:
            if p.startswith("第") and len(p) < 30 and "章" in p:
                flush(); sec = p; continue
            cur.append(p); cur_len += len(p)
            if cur_len >= max_len:
                flush()
        flush()
    return chunks


def main():
    os.makedirs(DATA, exist_ok=True)
    stats = {}

    print("[1/6] 抽取用户自有资料 D:\\中医药资料 ...")
    user_docs = extract_user_corpus()
    stats["user_documents"] = len(user_docs)
    stats["user_chars"] = sum(len(t) for _, _, t in user_docs)

    print("[2/6] 抽取开源语料 ...")
    zh = load_zhongyi()
    sp = load_shizhengpt()
    print(f"  zhongyi-books {len(zh)} 本 / ShizhenGPT {len(sp)} 篇")
    stats["zhongyi_books"] = len(zh)
    stats["shizhengpt_docs"] = len(sp)

    print("[3/6] 构建知识库分块 ...")
    chunks = make_chunks(user_docs + zh + sp)
    for i, c in enumerate(chunks):
        c["id"] = f"c{i:07d}"
    with open(os.path.join(DATA, "kb_chunks.jsonl"), "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    from collections import Counter
    stats["kb_chunks"] = len(chunks)
    stats["kb_chunks_by_source"] = dict(Counter(c["source"] for c in chunks))
    stats["kb_chars"] = sum(len(c["text"]) for c in chunks)
    print(f"  知识库 {len(chunks)} 块 / {stats['kb_chars']/1e6:.2f}M 字  来源分布 {stats['kb_chunks_by_source']}")

    print("[4/6] 处理白泽语料（领域过滤 + 去重 + 切分）...")
    baize = load_baize()
    stats["baize_raw"] = len(baize)
    seen, tcm_recs = set(), []
    for r in baize:
        ins = (r.get("instruction") or "").strip()
        outp = (r.get("output") or "").strip()
        if not ins or not outp:
            continue
        k = dedup_key(ins)
        if k in seen:
            continue
        seen.add(k)
        if not is_tcm(ins + " " + outp, min_hits=2):
            continue
        tcm_recs.append({"instruction": ins, "input": r.get("input") or "", "output": outp})
    stats["baize_dedup"] = len(seen)
    stats["baize_tcm"] = len(tcm_recs)
    print(f"  原始 {len(baize)} → 去重后 {len(seen)} → 中医药相关 {len(tcm_recs)}")

    random.shuffle(tcm_recs)
    n_eval = 2000
    eval_pool = tcm_recs[:n_eval]
    train_pool = tcm_recs[n_eval:]

    print("[5/6] 组装训练集与评测集 ...")
    orig_train = E.read_jsonl(os.path.join(DATA, "train.jsonl"))
    instr = load_tcm_instruction(limit=6000)
    stats["tcm_instruction"] = len(instr)

    train_v2 = train_pool[:20000] + instr + orig_train
    random.shuffle(train_v2)
    with open(os.path.join(DATA, "train_v2.jsonl"), "w", encoding="utf-8") as f:
        for r in train_v2:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats["train_v2"] = len(train_v2)

    # 生成质量评测集：白泽留出 + 原有 20 题 + 原有 40 条测试
    eval_gen = []
    for i, r in enumerate(eval_pool[:300]):
        eval_gen.append({"qid": f"B{i:04d}", "src": "baize_holdout", "question": r["instruction"],
                         "reference": r["output"], "type": "中医药开放问答"})
    with open(os.path.join(DATA, "eval_questions.json"), encoding="utf-8") as f:
        for r in json.load(f):
            eval_gen.append({"qid": f"E{r['id']:02d}", "src": "eval_questions", "question": r["question"],
                             "reference": r["reference"], "type": r.get("type", "")})
    for i, r in enumerate(E.read_jsonl(os.path.join(DATA, "test.jsonl")), 1):
        eval_gen.append({"qid": f"T{i:03d}", "src": "test", "question": r["instruction"],
                         "reference": r["output"], "type": "原有测试集"})
    with open(os.path.join(DATA, "eval_gen.jsonl"), "w", encoding="utf-8") as f:
        for r in eval_gen:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stats["eval_gen"] = len(eval_gen)

    # 选择题评测集（TCMQA）
    df = load_tcmqa()
    mcq = []
    for i, row in df.head(800).iterrows():
        ch = row.get("choices")
        try:
            choices = list(ch) if ch is not None else []
        except Exception:
            choices = []
        ans = row.get("answer")
        try:
            ans = list(ans) if hasattr(ans, "__iter__") and not isinstance(ans, str) else [ans]
        except Exception:
            ans = [ans]
        mcq.append({"qid": f"Q{i:05d}", "question": row.get("question"), "choices": choices,
                    "answer": [a for a in ans if a is not None], "explanation": row.get("explanation"),
                    "topic": row.get("topic"), "difficulty": row.get("difficulty_raw")})
    with open(os.path.join(DATA, "eval_mcq.jsonl"), "w", encoding="utf-8") as f:
        for r in mcq:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    stats["eval_mcq"] = len(mcq)

    # 术语表
    lex = E.build_lexicon(train_pool[:8000] + orig_train, min_count=2)
    with open(os.path.join(DATA, "lexicon.json"), "w", encoding="utf-8") as f:
        json.dump(sorted(lex), f, ensure_ascii=False)
    stats["lexicon_terms"] = len(lex)

    stats["leakage_policy"] = {
        "baize": "前2000条为评测留出池，不进入train_v2；train_v2取自其余条目",
        "eval_questions/test.jsonl": "原有评测集，与train_v2无重叠",
        "tcmqa": "仅用于选择题评测，不参与训练",
        "tcminstruction": "仅进入训练集",
    }
    with open(os.path.join(DATA, "data_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print("\n=== 统计 ===")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
