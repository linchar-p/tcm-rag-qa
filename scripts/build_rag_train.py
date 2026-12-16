# -*- coding: utf-8 -*-
"""构造 RAG 格式对齐的长答案训练数据（新 B 模块重训用）

根因：现有合并模型只用了 194 条纯问答训练（train.jsonl, max_steps=39），
      且训练格式为「纯问题→答案」，推理格式为「【参考资料】…【问题】…」，
      分布不匹配导致回答塌缩（平均 64.9 字，47.5% 过短）。

本脚本：
  1) 从 train_v2.jsonl（28194 条长答案，未进过训练）采样
  2) 用 bge-base-zh 对问题编码，从 68868 块知识库检索 top-k 真实段落
  3) 术语召回过滤：只保留「答案在检索段落中有依据」的样本（抑制幻觉）
  4) 构造与 exp_ab_week.py 推理端完全一致的输入格式：
       system = SYS_BASE
       user   = 【参考资料】\n{context}\n\n【问题】{question}
       answer = train_v2 的 output（长答案）
  5) 固定 seed，记录每阶段统计到 stats json

用法：
  python scripts/build_rag_train.py --n 4000 --topk 5 --seed 20261123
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
INDEX = os.path.join(BASE, "outputs", "index")
EMB_MODEL = os.path.join(BASE, "models", "bge-base-zh-v1.5")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

# 与 exp_ab_week.py 推理端完全一致的 system
SYS_BASE = ("你是专业的中医药领域智能问答助手。请严格依据【参考资料】回答，"
            "资料中没有的内容不要编造；引用时注明出处。")


def build_context(chunks):
    """与 exp_ab_week.py 的 build_context 完全一致。"""
    return "\n\n".join(
        f"【{c.get('source', 'kb')}·{str(c.get('title', ''))[:24]}】{c.get('text', '')}"
        for c in chunks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000, help="目标训练样本数")
    ap.add_argument("--pool", type=int, default=12000, help="候选池大小（从 train_v2 前 pool 条里筛）")
    ap.add_argument("--topk", type=int, default=5)
    ap.add_argument("--min-recall", type=float, default=0.30, help="答案术语被检索段落覆盖的最低比例")
    ap.add_argument("--min-len", type=int, default=150)
    ap.add_argument("--max-len", type=int, default=700)
    ap.add_argument("--seed", type=int, default=20261123)
    ap.add_argument("--out", default="train_rag_r1.jsonl")
    args = ap.parse_args()
    rnd = random.Random(args.seed)

    t0 = time.time()
    recs = E.read_jsonl(os.path.join(DATA, "train_v2.jsonl"))
    print(f"[1/6] train_v2 共 {len(recs)} 条", flush=True)

    # 候选池：长度合格 + 领域问题长度合格
    cand = [r for r in recs[:args.pool]
            if args.min_len <= len(r.get("output", "")) <= args.max_len
            and len(r.get("instruction", "")) >= 8]
    rnd.shuffle(cand)
    cand = cand[:args.n * 3]  # 多取一些以便 recall 过滤后仍够 n 条
    print(f"[2/6] 长度合格候选 {len(cand)} 条（目标 {args.n}）", flush=True)

    # 知识库与向量
    chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
    emb = np.load(os.path.join(INDEX, "bge_chunks_emb.npy"), mmap_mode="r")
    print(f"[3/6] 知识库 {len(chunks)} 块，向量 {emb.shape}", flush=True)

    from transformers import AutoModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(EMB_MODEL, trust_remote_code=True)
    model = AutoModel.from_pretrained(EMB_MODEL, dtype=torch.float16, trust_remote_code=True).cuda().eval()

    def encode(texts, is_query=True):
        out = []
        B = 64
        with torch.no_grad():
            for i in range(0, len(texts), B):
                bt = texts[i:i + B]
                if is_query:
                    bt = ["为这个句子生成表示以用于检索相关文章：" + t for t in bt]
                e = tok(bt, padding=True, truncation=True, max_length=256, return_tensors="pt").to("cuda")
                h = model(**e).last_hidden_state[:, 0]
                h = torch.nn.functional.normalize(h, dim=-1)
                out.append(h.cpu().numpy().astype(np.float32))
        return np.concatenate(out, 0)

    qs = [r["instruction"] for r in cand]
    qe = encode(qs, True)
    print(f"[4/6] 查询编码完成 {qe.shape}  ({time.time()-t0:.0f}s)", flush=True)

    # 批量检索（矩阵乘，float32 查询 × float16 文档）
    E_mat = np.asarray(emb, dtype=np.float32)
    lexicon = set(json.load(open(os.path.join(DATA, "lexicon.json"), encoding="utf-8")))

    out_rows = []
    stats = {"pool": len(cand), "target": args.n, "min_recall": args.min_recall,
             "kept": 0, "dropped_recall": 0, "recall_sum": 0.0,
             "ctx_chars_sum": 0, "ans_chars_sum": 0, "input_chars_sum": 0}
    B = 256
    for s in range(0, len(qe), B):
        sims = qe[s:s + B] @ E_mat.T            # (b, 68868)
        top = np.argpartition(-sims, args.topk, axis=1)[:, :args.topk]
        for j, idxs in enumerate(top):
            rec = cand[s + j]
            got = [chunks[int(i)] for i in idxs]
            ref_terms = E.extract_terms(rec["output"], lexicon)
            hit = 0
            for c in got:
                ct = c.get("text", "")
                hit += sum(1 for t in ref_terms if t in ct)
            rc = hit / max(len(ref_terms), 1)
            stats["recall_sum"] += rc
            if rc < args.min_recall:
                stats["dropped_recall"] += 1
                continue
            context = build_context(got)
            user = f"【参考资料】\n{context}\n\n【问题】{rec['instruction']}"
            out_rows.append({
                "instruction": user,
                "input": "",
                "output": rec["output"],
                "_q": rec["instruction"],
                "_recall": round(rc, 3),
            })
            stats["ctx_chars_sum"] += len(context)
            stats["ans_chars_sum"] += len(rec["output"])
            stats["input_chars_sum"] += len(user)
        if (s // B) % 10 == 0:
            print(f"    检索 {min(s+B, len(qe))}/{len(qe)}  已留 {len(out_rows)}", flush=True)
        if len(out_rows) >= args.n:
            break

    out_rows = out_rows[:args.n]
    stats["kept"] = len(out_rows)
    stats["avg_recall"] = round(stats["recall_sum"] / max(stats["pool"], 1), 3)
    stats["avg_ctx_chars"] = round(stats["ctx_chars_sum"] / max(len(out_rows), 1), 1)
    stats["avg_ans_chars"] = round(stats["ans_chars_sum"] / max(len(out_rows), 1), 1)
    stats["avg_input_chars"] = round(stats["input_chars_sum"] / max(len(out_rows), 1), 1)

    out_path = os.path.join(DATA, args.out)
    with open(out_path, "w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # token 长度统计（决定 max_len）
    try:
        qtok = AutoTokenizer.from_pretrained(
            os.path.join(BASE, "models", "Qwen2.5-1.5B-Instruct"), trust_remote_code=True)
        lens = []
        for r in out_rows[:300]:
            text = qtok.apply_chat_template(
                [{"role": "system", "content": SYS_BASE},
                 {"role": "user", "content": r["instruction"]},
                 {"role": "assistant", "content": r["output"]}],
                tokenize=False, add_generation_prompt=False)
            lens.append(len(qtok(text, truncation=False)["input_ids"]))
        lens.sort()
        stats["token_len_mean"] = round(sum(lens) / len(lens), 1)
        stats["token_len_p50"] = lens[len(lens) // 2]
        stats["token_len_p90"] = lens[int(len(lens) * 0.9)]
        stats["token_len_max"] = lens[-1]
        stats["token_len_gt1024"] = round(sum(1 for x in lens if x > 1024) / len(lens), 3)
    except Exception as ex:
        stats["token_len_error"] = str(ex)

    stats["elapsed_sec"] = round(time.time() - t0, 1)
    stats["out"] = out_path
    s_path = out_path.replace(".jsonl", "_stats.json")
    with open(s_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    print(f"\n完成: {out_path}", flush=True)
    print(json.dumps(stats, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
