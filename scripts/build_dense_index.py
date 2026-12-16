# -*- coding: utf-8 -*-
"""构建稠密向量索引（bge-base-zh-v1.5）"""
import os, sys, time, json
import numpy as np
import torch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "outputs", "index")
EMB_MODEL = os.path.join(BASE, "models", "bge-base-zh-v1.5")
os.makedirs(OUT, exist_ok=True)

from transformers import AutoModel, AutoTokenizer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eval_lib as E

BATCH, MAXLEN = 96, 512
chunks = E.read_jsonl(os.path.join(DATA, "kb_chunks.jsonl"))
print(f"待编码 {len(chunks)} 块", flush=True)

tok = AutoTokenizer.from_pretrained(EMB_MODEL, trust_remote_code=True)
model = AutoModel.from_pretrained(EMB_MODEL, dtype=torch.float16, trust_remote_code=True).cuda().eval()

def embed(texts, is_query=False):
    if is_query:
        texts = ["为这个句子生成表示以用于检索相关文章：" + t for t in texts]
    outs = []
    with torch.no_grad():
        for i in range(0, len(texts), BATCH):
            b = tok(texts[i:i + BATCH], padding=True, truncation=True, max_length=MAXLEN,
                    return_tensors="pt").to("cuda")
            h = model(**b).last_hidden_state[:, 0]     # CLS pooling
            h = torch.nn.functional.normalize(h, dim=-1)
            outs.append(h.cpu().numpy().astype(np.float16))
            if (i // BATCH) % 50 == 0:
                print(f"  {i+len(b)}/{len(texts)}", flush=True)
    return np.concatenate(outs, 0)

t0 = time.time()
emb = embed([c["text"] for c in chunks])
np.save(os.path.join(OUT, "bge_chunks_emb.npy"), emb)
print(f"向量矩阵 {emb.shape} 保存到 outputs/index/bge_chunks_emb.npy，耗时 {time.time()-t0:.0f}s")

# 查询向量（评测集全部问题）
items = E.read_jsonl(os.path.join(DATA, "eval_gen.jsonl"))
qemb = embed([it["question"] for it in items], is_query=True)
np.save(os.path.join(OUT, "bge_query_emb.npy"), qemb)
with open(os.path.join(OUT, "qids.json"), "w", encoding="utf-8") as f:
    json.dump([it["qid"] for it in items], f)
print(f"查询向量 {qemb.shape} 完成，总耗时 {time.time()-t0:.0f}s")
