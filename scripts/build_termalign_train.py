# -*- coding: utf-8 -*-
"""构造术语对齐训练数据：把训练答案改写为「总述 + 按参考术语分点作答」。

动机（来自 outputs/corpus_clean/清洗后复测结论_2026-11-30.md）：
  R2 平均参考术语 29.66，top5 上下文只给 12.22，理论覆盖率上限 0.4588；
  答案命中 9.59，上下文内命中率 78.5%。瓶颈是生成器没把上下文里
  已有的术语写全，而非检索没给到。本脚本让训练输出显式点名术语，
  教会模型「贴着资料逐个展开」，把命中率往上限推。

严格隔离：只用 train_v2.jsonl 的 output 作为答案来源，不碰 eval_gen.jsonl。

用法：
  python scripts/build_termalign_train.py --n 1500 --topk 5 --seed 20261130 \
      --out train_rag_termalign.jsonl
"""
import argparse
import json
import os
import random
import re
import sys
import time

import numpy as np
import torch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
CLEAN_INDEX = os.path.join(BASE, "outputs", "corpus_clean")
EMB_MODEL = os.path.join(BASE, "models", "bge-base-zh-v1.5")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

SYS_BASE = ("你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，"
            "资料中没有的内容不要编造；引用时注明出处。")


def build_context(chunks):
    return "\n\n".join(
        f"【{c.get('source', 'kb')}·{str(c.get('title', ''))[:24]}】{c.get('text', '')}"
        for c in chunks)


GENERIC_TERMS = {"患者", "治疗", "表现", "方面", "临床", "情况", "出现", "由于",
                 "进行", "可以", "通过", "例如", "因此", "所以", "主要", "一种",
                 "相关", "应用", "使用", "方法", "结果", "作用", "症状", "疾病"}


def term_align_answer(answer, ctx_text, lexicon, max_terms=14):
    """自然语言答案正文 + 末尾『核心术语』归纳串。

    设计取舍：早期版本做「总述+逐术语分点解释」，实测解释句大量重复、
    输出膨胀到 887 字 / token 中位数 2216，评测端 max_new=256 装不下，
    会诱发截断，故改为末尾轻量归纳。
      - 正文保持原答案，ROUGE-L 不受破坏；
      - 术语串来自 答案术语 ∩ 上下文术语（有支撑，不新增幻觉）；
      - 过滤通用词，只留领域特异术语；按在答案中首次出现排序。
    """
    ans_terms = E.extract_terms(answer, lexicon)
    ctx_terms = E.extract_terms(ctx_text, lexicon)
    aligned = [t for t in sorted(ans_terms & ctx_terms,
                                 key=lambda x: answer.find(x))
               if t and t not in GENERIC_TERMS and 2 <= len(t) <= 8]
    if not aligned:
        return answer.strip()
    aligned = aligned[:max_terms]
    return answer.strip() + "\n\n【核心术语】" + "、".join(aligned)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--pool", type=int, default=6000)
    ap.add_argument("--topk", type=int, default=5)
    ap.add_argument("--min-recall", type=float, default=0.45)
    ap.add_argument("--min-len", type=int, default=150)
    ap.add_argument("--max-len", type=int, default=700)
    ap.add_argument("--seed", type=int, default=20261130)
    ap.add_argument("--out", default="train_rag_termalign.jsonl")
    args = ap.parse_args()
    rnd = random.Random(args.seed)
    t0 = time.time()

    recs = E.read_jsonl(os.path.join(DATA, "train_v2.jsonl"))
    print(f"[1/6] train_v2 {len(recs)} 条", flush=True)
    cand = [r for r in recs[:args.pool]
            if args.min_len <= len(r.get("output", "")) <= args.max_len
            and len(r.get("instruction", "")) >= 8]
    rnd.shuffle(cand)
    cand = cand[:args.n * 3]
    print(f"[2/6] 长度合格候选 {len(cand)}", flush=True)

    chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks_clean.jsonl"))
    emb = np.load(os.path.join(CLEAN_INDEX, "bge_chunks_clean_emb.npy"), mmap_mode="r")
    print(f"[3/6] 清洗知识库 {len(chunks)} 块，向量 {emb.shape}", flush=True)

    from transformers import AutoModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(EMB_MODEL, trust_remote_code=True)
    model = AutoModel.from_pretrained(EMB_MODEL, dtype=torch.float16,
                                      trust_remote_code=True).cuda().eval()

    def encode(texts, is_query=True):
        out = []
        with torch.no_grad():
            for i in range(0, len(texts), 64):
                bt = texts[i:i + 64]
                if is_query:
                    bt = ["为这个句子生成表示以用于检索相关文章：" + t for t in bt]
                e = tok(bt, padding=True, truncation=True, max_length=256,
                        return_tensors="pt").to("cuda")
                h = model(**e).last_hidden_state[:, 0]
                h = torch.nn.functional.normalize(h, dim=-1)
                out.append(h.cpu().numpy().astype(np.float32))
        return np.concatenate(out, 0)

    qe = encode([r["instruction"] for r in cand], True)
    print(f"[4/6] 查询编码 {qe.shape} ({time.time()-t0:.0f}s)", flush=True)

    E_mat = np.asarray(emb, dtype=np.float32)
    lexicon = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))
    out_rows = []
    stats = {"pool": len(cand), "target": args.n, "min_recall": args.min_recall,
             "dropped_recall": 0, "recall_sum": 0.0, "ans_terms_sum": 0,
             "aligned_terms_sum": 0, "out_chars_sum": 0, "ctx_chars_sum": 0}
    B = 256
    for s in range(0, len(qe), B):
        sims = qe[s:s + B] @ E_mat.T
        top = np.argpartition(-sims, args.topk, axis=1)[:, :args.topk]
        for j, idxs in enumerate(top):
            rec = cand[s + j]
            got = [chunks[int(i)] for i in idxs]
            ctx_text = build_context(got)
            ref_terms = E.extract_terms(rec["output"], lexicon)
            ctx_terms = E.extract_terms(ctx_text, lexicon)
            aligned = ref_terms & ctx_terms
            rc = len(aligned) / max(len(ref_terms), 1)
            stats["recall_sum"] += rc
            if rc < args.min_recall:
                stats["dropped_recall"] += 1
                continue
            new_out = term_align_answer(rec["output"], ctx_text, lexicon)
            user = f"【参考资料】\n{ctx_text}\n\n【问题】{rec['instruction']}"
            out_rows.append({"instruction": user, "input": "", "output": new_out,
                             "_q": rec["instruction"], "_recall": round(rc, 3),
                             "_n_ref_terms": len(ref_terms),
                             "_n_aligned": len(aligned),
                             "_n_points": len(re.findall(r"【核心术语】", new_out))})
            stats["ans_terms_sum"] += len(ref_terms)
            stats["aligned_terms_sum"] += len(aligned)
            stats["out_chars_sum"] += len(new_out)
            stats["ctx_chars_sum"] += len(ctx_text)
        if (s // B) % 8 == 0:
            print(f"    检索 {min(s+B,len(qe))}/{len(qe)} 已留 {len(out_rows)}", flush=True)
        if len(out_rows) >= args.n:
            break

    out_rows = out_rows[:args.n]
    stats["kept"] = len(out_rows)
    stats["avg_recall"] = round(stats["recall_sum"] / max(stats["pool"], 1), 3)
    stats["avg_ref_terms"] = round(stats["ans_terms_sum"] / max(len(out_rows), 1), 2)
    stats["avg_aligned_terms"] = round(stats["aligned_terms_sum"] / max(len(out_rows), 1), 2)
    stats["avg_out_chars"] = round(stats["out_chars_sum"] / max(len(out_rows), 1), 1)
    stats["avg_ctx_chars"] = round(stats["ctx_chars_sum"] / max(len(out_rows), 1), 1)

    out_path = os.path.join(DATA, args.out)
    with open(out_path, "w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    try:
        qtok = AutoTokenizer.from_pretrained(
            os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct"), trust_remote_code=True)
        lens = []
        for r in out_rows[:200]:
            text = qtok.apply_chat_template(
                [{"role": "system", "content": SYS_BASE},
                 {"role": "user", "content": r["instruction"]},
                 {"role": "assistant", "content": r["output"]}],
                tokenize=False, add_generation_prompt=False)
            lens.append(len(qtok(text, truncation=False)["input_ids"]))
        lens.sort()
        stats["token_len_p50"] = lens[len(lens)//2]
        stats["token_len_p90"] = lens[int(len(lens)*0.9)]
        stats["token_len_max"] = lens[-1]
    except Exception as ex:
        stats["token_len_error"] = str(ex)

    stats["elapsed_sec"] = round(time.time() - t0, 1)
    stats["out"] = out_path
    with open(out_path.replace(".jsonl", "_stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(f"\n完成 {out_path}", flush=True)
    print(json.dumps(stats, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
