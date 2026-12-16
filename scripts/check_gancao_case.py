# -*- coding: utf-8 -*-
"""固化「甘草 + 甘遂」一例的检索与答案证据，供开题报告引用。

要证明的三件事：
1) 这次问句的 top5 里确实有一块写着“不宜与甘草同用”（即检索并非召回不到）；
2) 答案结论正确（不能同用）；
3) 答案里给出的理由（引《神农本草经》《伤寒论》）在 top5 原文中查不到，
   也就是说依据被模型替换掉了。
"""
import json, re, sys
from gradio_client import Client

OUT = 'outputs/reason_layer/证据_甘草甘遂检索_2026-12-13.json'
Q = '甘草和甘遂能一起用吗？'


def norm(s):
    return re.sub(r'\s+', '', s)


kb = {}
for line in open('data/kb_chunks.jsonl', encoding='utf-8'):
    r = json.loads(line)
    kb[norm(r['text'])] = r

c = Client('http://127.0.0.1:7860', verbose=False)
chat, qbox, src, reason = c.predict(Q, [], api_name='/submit_question')
answer = chat[-1]['content'][0]['text'] if isinstance(chat[-1]['content'], list) else str(chat[-1])

# 解析来源卡片：编号 + 标题 + 片段
cards = re.findall(r'<span class="src-no">(\d+)</span><span class="src-title-text">(.*?)</span>'
                   r'.*?<p class="src-text">(.*?)</p>', src, re.S)
picked = []
for no, title, seg in cards:
    seg_plain = re.sub(r'<[^>]+>', '', seg)
    tail = norm(seg_plain)[:40]
    cid = next((r['id'] for k, r in kb.items() if tail and tail in k), None)
    picked.append({
        'no': int(no),
        'title': title,
        'chunk_id': cid,
        'has_bujia_gancao': '不宜与甘草同用' in seg_plain,
        'has_fanwei_word': ('十八反' in seg_plain or '十九畏' in seg_plain),
        'snippet': re.sub(r'\s+', ' ', seg_plain)[:120],
    })

ctx_text = ''.join(norm(p['snippet']) for p in picked)
# 用块 id 取完整原文再核对，避免片段截断造成误判
ctx_full = ''
for p in picked:
    if p['chunk_id']:
        for line in open('data/kb_chunks.jsonl', encoding='utf-8'):
            r = json.loads(line)
            if r['id'] == p['chunk_id']:
                ctx_full += norm(r['text'])
                break
claims = [
    '甘草“主利咽”',
    '甘遂“主利水道，去三虫”',
    '大黄甘遂汤',
]
claim_check = []
for cl in claims:
    key = re.sub(r'[“”《》]', '', cl)
    core = re.sub(r'[,，。；;]', '', key)
    claim_check.append({
        'claim': cl,
        'found_in_top5': core in ctx_full,
        'note': '按块 id 取完整原文（非片段）检索',
    })

res = {
    'question': Q,
    'answer': answer,
    'answer_conclusion_correct': ('不能' in answer[:30] or '不可' in answer[:30]),
    'picked_top5': picked,
    'n_with_bujia_gancao': sum(1 for p in picked if p['has_bujia_gancao']),
    'n_with_fanwei_word': sum(1 for p in picked if p['has_fanwei_word']),
    'claims_check': claim_check,
    'source': 'web_demo retrieve(): bge-base-zh-v1.5 top10 + bge-reranker-v2-m3 取 top5 + BM25 RRF(alpha=0.5)',
}
json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

print('top5 中写明“不宜与甘草同用”的块数：', res['n_with_bujia_gancao'])
print('top5 中带“十八反/十九畏”字样的块数：', res['n_with_fanwei_word'])
for p in picked:
    print(f"  {p['no']}. [{p['chunk_id']}] 不宜与甘草同用={p['has_bujia_gancao']} | {p['snippet'][:60]}")
print('\n答案首句：', answer[:60])
print('结论正确：', res['answer_conclusion_correct'])
print('\n书证核对：')
for x in claim_check:
    print('  ', x['claim'], '→ 在top5中', x['found_in_top5'])
print('\n已写入', OUT)
