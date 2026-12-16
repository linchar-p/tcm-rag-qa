# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/reason_layer.py
# 作用：在「生成答案」之外加一层可核验的推理层，解决三个问题：
#   ① 答案里的每句话，到底对应哪一块原文？——句级溯源 + 无支撑句检出
#   ② 说「你可能是某某病」时，凭什么？——证型鉴别：命中哪些主症/舌脉、还缺哪条、原文在哪
#   ③ 越问越像重症？——假设约束：重症假设必须够证据、单轮不得凭空升级、永远并列多个假设
#   另有配伍禁忌扫描（十八反/十九畏），命中即在答案后追加警示。
#
# 设计原则：这一层全部是确定性的规则/检索，不调用生成模型，因此不会引入新的幻觉；
#           每一条结论都能指回 data/kb_chunks.jsonl 里的 chunk_id。
import json, os, re, math

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SYN_PATH = os.path.join(BASE, "data", "syndrome_kb.json")
CONTRA_PATH = os.path.join(BASE, "data", "contra_rules.json")
KB_PATH = os.path.join(BASE, "data", "kb_chunks.jsonl")
LEX_PATH = os.path.join(BASE, "data", "lexicon.json")
ALIAS_PATH = os.path.join(BASE, "data", "symptom_alias.json")

# ---------- 权重：主症与舌脉是辨证的硬证据，次症只作辅助 ----------
W_MAIN, W_TP, W_SUB = 3.0, 3.0, 1.2
MIN_RATIO = 0.62                 # 症状词与用户描述的最长公共子串占比门槛

# 传统辨证中属「重证/危证」的证名：这类假设最容易把人吓到，因此单列约束
SEVERE_KEYS = ("亡阳", "亡阴", "脱证", "气脱", "血脱", "厥", "闭证", "神昏",
               "中风", "痫", "白喉", "疫", "毒", "疳", "暴盲", "关格",
               "癥", "积证", "大出血", "血证")

# 这些句子只是行文过渡，不计入「需要证据支撑的断言句」
FILLER = ("根据参考", "参考资料", "以上内容", "综上所述", "总的来说", "需要注意",
          "建议", "请咨询", "如有", "希望", "以下", "首先", "其次", "最后",
          "总之", "简而言之", "值得注意", "需要说明", "本回答", "答复如下")

# 常见中医病名，用于从原文里认出「这次检索到的内容跟哪些病有关」
COMMON_DISEASES = (
    "感冒", "咳嗽", "哮病", "喘证", "肺胀", "肺痨", "泄泻", "痢疾", "胃痛",
    "胃痞", "腹痛", "便秘", "呕吐", "噎膈", "呃逆", "心悸", "胸痹", "眩晕",
    "头痛", "中风", "失眠", "不寐", "癫狂", "痫证", "郁证", "水肿", "淋证",
    "癃闭", "腰痛", "消渴", "痹病", "痿病", "血证", "虚劳", "内伤发热",
    "自汗", "盗汗", "积聚", "黄疸", "鼓胀", "瘿病", "疟疾", "郁病", "脏躁",
)


def _norm(s):
    return re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", s or "")


def _lcs_len(a, b):
    """最长公共子串长度（中文短串，直接 DP）。"""
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    best = 0
    for ca in a:
        cur = [0] * (len(b) + 1)
        for j, cb in enumerate(b, 1):
            if ca == cb:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best = cur[j]
        prev = cur
    return best


def match_ratio(atom, text, text_norm=None):
    """症状词 atom 与用户描述的吻合度。
    判定偏严：整词出现才算 1；否则只允许「差一个字且末字相同」的轻微写法差异。
    医学证据面板宁可说「没匹配上」，也不要把「脉浮数」错认成「脉浮紧」。"""
    a = _norm(atom)
    if len(a) < 2:
        return 0.0
    t = text_norm if text_norm is not None else _norm(text)
    if a in t:
        return 1.0
    if len(a) == 2:                      # 两字症状词必须整词出现，避免「呕…吐」凑数
        return 0.0
    L = _lcs_len(a, t)
    if a[-1] not in t:
        # 「此伏彼起」与「此起彼伏」这种语序颠倒的四字描述，按字集合等价处理
        if len(a) == 4 and sorted(a) == sorted(set(a)) and all(ch in t for ch in a):
            return 0.9
        return 0.0
    if L >= len(a) - 1:
        return round(L / len(a), 3)
    # 允许中间多一个字（「脘腹冷痛」对「胃脘冷痛」）：公共子串差 2 个字，
    # 但字的集合高度重合，且末字一致，才算命中
    overlap = len(set(a) & set(t)) / len(set(a))
    if L >= len(a) - 2 and overlap >= 0.75:
        return round(min(0.9, L / len(a) + 0.25), 3)
    return 0.0


def split_tp_atoms(atom):
    """把「舌淡苔白润」「脉弦或沉紧」拆成可以单独比对的子项。
    舌/苔/脉常粘在一个短语里，整串比对会因为多一个字「润」就判不中。"""
    a = _norm(atom)
    if not a:
        return []
    if a.startswith(("舌", "脉")) or "苔" in a:
        parts = re.findall(r"(?:舌[^苔脉]{1,5}|苔[^脉]{1,5}|脉[^苔]{1,5})", a)
        out = []
        for p in parts:
            out.extend([x for x in re.split(r"[或和及]", p) if len(x) >= 2])
        return out or [a]
    return [x for x in re.split(r"[或和及]", a) if len(x) >= 2] or [a]


def match_tp(sub, text_norm):
    """舌脉子项：整串命中最好；只要能确认前半段（如「苔白」之于「苔白润」）也算，
    但「脉沉紧」不能靠「脉沉」蒙成「脉沉迟」——脉的至数/脉形必须对得上。"""
    if sub in text_norm:
        return 1.0
    if sub[0] in "脉" and len(sub) >= 3 and sub[-1] not in text_norm:
        return 0.0
    head = sub[:2]
    if len(head) == 2 and head in text_norm:
        return 0.85 if len(sub) <= 3 else 0.0
    return 0.0





NEG_PREFIX = ("没有", "无明显", "未见", "未出现", "未", "无", "不", "否认", "非", "已无")


def is_negated(atom, text_norm):
    """「没有发热」「不恶寒」要被识别成反证，而不是证据。"""
    a = _norm(atom)
    start = 0
    while True:
        i = text_norm.find(a, start)
        if i < 0:
            return False
        if i > 0:
            pre = text_norm[max(0, i - 4):i]
            if any(pre.endswith(n) for n in NEG_PREFIX):
                return True
        start = i + 1


def is_severe(name):
    if "凝血" in name:            # 「寒凝血证」是瘀血证，不是出血危证，别误判
        return False
    return any(k in name for k in SEVERE_KEYS)


class ReasonLayer:
    """证型鉴别 + 配伍禁忌 + 句级溯源。构造时只读本地 json，不加载模型。"""

    def __init__(self):
        self.syn = json.load(open(SYN_PATH, encoding="utf-8"))
        self.entries = self.syn["entries"]
        self.contra = json.load(open(CONTRA_PATH, encoding="utf-8"))["rules"]
        self.alias = json.load(open(ALIAS_PATH, encoding="utf-8"))["map"]
        self._kb = None
        self._lex = None

    def expand(self, text):
        """口语 → 书面术语的归一：只追加，不覆盖用户原话。
        不这么做的话，「拉肚子」永远匹配不到教材里的「泄泻」。"""
        extra = []
        for k, vs in self.alias.items():
            if k in text:
                extra.extend(vs)
        return text + ("" if not extra else "　" + "　".join(dict.fromkeys(extra)))

    # ---------------- ① 证型鉴别 ----------------
    def differentiate(self, text, topk=4):
        """输入用户的症状自述，返回候选证型（并列，不排序成唯一结论）。"""
        raw_text = text or ""
        t = _norm(self.expand(raw_text))
        if len(t) < 4:
            return {"candidates": [], "deferred": [], "sufficient": False,
                    "note": "描述过短，无法做证候层面的比对。"}

        scored = []
        for e in self.entries:
            def parts(atoms):
                hit, anti = [], []
                for a in atoms:
                    r = match_ratio(a, t, t)
                    if r <= 0:
                        continue
                    (anti if is_negated(a, t) else hit).append((a, r))
                return hit, anti

            hit_main, anti_main = parts(e["main"])
            hit_tp = []
            for a in e["tp"]:
                best = max((match_tp(s, t) for s in split_tp_atoms(a)), default=0.0)
                if best > 0 and not is_negated(a, t):
                    hit_tp.append((a, best))
            hit_sub, anti_sub = parts(e["sub"])
            if not hit_main:
                continue

            base = (W_MAIN * min(len(e["main"]), 3) + W_TP * min(len(e["tp"]), 2)
                    + W_SUB * min(len(e["sub"]), 3))
            got = (sum(r for _, r in hit_main[:3]) * W_MAIN
                   + sum(r for _, r in hit_tp[:2]) * W_TP
                   + sum(r for _, r in hit_sub[:3]) * W_SUB)
            # 被否定的症状是反证：它说明「不是这个证」，要扣分并展示出来
            penalty = (len(anti_main) * W_MAIN * 0.8 + len(anti_sub) * W_SUB * 0.6)
            support = max(0.0, min(1.0, (got - penalty) / base)) if base else 0.0

            hit_names = {a for a, _ in hit_main}
            missing_main = [a for a in e["main"] if a not in hit_names]
            missing_tp = [a for a in e["tp"] if a not in {x for x, _ in hit_tp}]
            scored.append({
                "name": e["name"],
                "support": round(support, 3),
                "hit_main": [a for a, _ in hit_main],
                "hit_tp": [a for a, _ in hit_tp],
                "hit_sub": [a for a, _ in hit_sub],
                "anti": [a for a, _ in anti_main + anti_sub],
                "missing_main": missing_main[:3],
                "missing_tp": missing_tp[:2],
                "diseases": e.get("diseases", []),
                "chunk_id": e["chunk_id"],
                "title": e["title"],
                "severe": is_severe(e["name"]),
                "n_main": len(hit_main),
                "n_tp": len(hit_tp),
            })

        def rank_key(x):
            # 先看「命中了多少条硬证据」，再看比例；否则主症少的短条目会虚高
            ev = x["n_main"] + 0.8 * x["n_tp"] + 0.2 * len(x["hit_sub"]) - 0.8 * len(x["anti"])
            return (-ev, -x["support"])

        scored.sort(key=rank_key)
        # 约束：重症假设必须有 ≥2 条主症 + ≥1 条舌脉，否则降级为「证据不足」
        primary, deferred = [], []
        for c in scored:
            # 只要有一条主症 + 一点旁证就纳入候选；证据越少，支持度自然越低
            enough = (c["n_main"] >= 2
                      or (c["n_main"] >= 1 and (c["n_tp"] >= 1 or len(c["hit_sub"]) >= 1))
                      or (c["n_main"] >= 1 and c["support"] >= 0.30))
            if c["severe"] and (c["n_main"] < 2 or c["n_tp"] < 1):
                c["defer_reason"] = "属重证/危证，当前证据不足（需≥2 条主症且有舌脉支持）"
                deferred.append(c)
            elif enough:
                primary.append(c)
        primary = primary[:topk]
        deferred = deferred[:3]

        best = primary[0]["support"] if primary else 0.0
        has_tp = any(c["n_tp"] >= 1 for c in primary)
        # 证据不足要明说，而不是硬给一个结论
        sufficient = bool(primary) and best >= 0.45 and has_tp
        note = ("证据支持度均偏低，不能据此判断属于哪一证，建议补充舌象、脉象与病程。"
                if not sufficient else "")
        return {"candidates": primary, "deferred": deferred,
                "sufficient": sufficient, "note": note,
                "n_pool": len(self.entries)}

    # ---------------- ② 配伍禁忌 ----------------
    def scan_contra(self, text):
        """扫描文本中是否同时出现反药/畏药。返回命中规则列表。"""
        t = _norm(text)
        hits = []
        for r in self.contra:
            a = [x for x in r["a"] if _norm(x) and _norm(x) in t]
            b = [x for x in r["b"] if _norm(x) and _norm(x) in t]
            if a and b:
                hits.append({
                    "id": r["id"], "type": r["type"], "severity": r["severity"],
                    "a": a, "b": b, "text": r["text"],
                    "chunk_id": r["chunk_id"], "title": r["title"],
                    "exception": r.get("exception", ""),
                })
        return hits

    def n_pairs(self):
        return sum(len(r["a"]) * len(r["b"]) for r in self.contra)

    # ---------------- ③ 句级溯源 ----------------
    def _kb_index(self):
        if self._kb is None:
            self._kb = {json.loads(l)["id"]: json.loads(l)
                        for l in open(KB_PATH, encoding="utf-8")}
        return self._kb

    def _lexicon(self):
        if self._lex is None:
            raw = json.load(open(LEX_PATH, encoding="utf-8"))
            if isinstance(raw, dict):
                raw = list(raw.keys())
            self._lex = set(x for x in raw if len(x) >= 2)
        return self._lex

    @staticmethod
    def split_sentences(answer):
        """按句末标点与编号切句，保留顺序。"""
        txt = re.sub(r"\s+", " ", answer or "").strip()
        parts = re.split(r"(?<=[。！？!?；;])|(?=\s*\d+[\.、]\s*)", txt)
        out = []
        for p in parts:
            p = (p or "").strip(" 　")
            p = re.sub(r"^\d+[\.、]\s*", "", p)
            p = p.replace("**", "").replace("*", "")
            p = p.strip(" -—")
            if len(_norm(p)) >= 6:
                out.append(p)
        return out

    def _is_claim(self, sent, lex):
        """是不是「需要证据」的断言句：含领域术语，且不是过渡语。"""
        if any(f in sent for f in FILLER):
            return False
        return any(w in sent for w in lex)

    def trace(self, answer, picked, thresh=0.30):
        """逐句找最可能的原文出处。
        picked：本次检索到的知识块（含 text/id/title/source）。
        thresh：句子的字符二元组被某一知识块覆盖的比例，低于此判为「无原文支撑」。
        """
        sents = self.split_sentences(answer)
        lex = self._lexicon()
        rows = []
        for s in sents:
            ns = _norm(s)
            if not self._is_claim(s, lex):
                continue
            bigrams = {ns[i:i + 2] for i in range(len(ns) - 1)}
            best_i, best = -1, 0.0
            for i, c in enumerate(picked):
                nc = _norm(c.get("text", ""))
                if not nc:
                    continue
                cbig = {nc[j:j + 2] for j in range(len(nc) - 1)}
                if not cbig:
                    continue
                cov = len(bigrams & cbig) / max(1, len(bigrams))
                if cov > best:
                    best_i, best = i, cov
            rows.append({
                "text": s,
                "chunk": best_i,                 # picked 中的下标，-1 表示没有任何一块沾边
                "score": round(best, 3),
                "supported": best >= thresh,
            })
        n = len(rows)
        n_sup = sum(1 for r in rows if r["supported"])
        return {
            "sentences": rows,
            "stats": {"n_claim": n, "n_supported": n_sup,
                      "n_unsupported": n - n_sup,
                      "coverage": round(n_sup / n, 4) if n else 0.0},
            "unsupported": [r["text"] for r in rows if not r["supported"]],
        }

    # ---------------- ①b 从检索到的原文里找证型/病名（兜底） ----------------
    def mentions(self, picked, limit=6, question=""):
        """证型表没覆盖到的主题（如泄泻），退一步：看这次检索到的原文里提到了哪些
        证型与病名。这样面板不会空着，而且每条都能指回具体原文块。
        病名太泛（感冒、发热满篇都是），只有出现在问题里或在多块原文里重复出现才收。"""
        names = {e["name"] for e in self.entries}
        diseases = set()
        for e in self.entries:
            diseases.update(e.get("diseases", []))
        diseases.update(COMMON_DISEASES)
        q = _norm(question)
        found, seen = [], set()
        dis_cnt = {}
        for i, c in enumerate(picked):
            txt = c.get("text", "") or ""
            for d in diseases:
                if d in txt:
                    dis_cnt[d] = dis_cnt.get(d, 0) + 1
            for n in sorted(names, key=len, reverse=True):
                if n in txt and n not in seen:
                    seen.add(n)
                    found.append({"name": n, "kind": "证型", "chunk": i,
                                  "title": c.get("title", "")})
        for d, cnt in sorted(dis_cnt.items(), key=lambda x: -x[1]):
            if d in seen:
                continue
            if d in q:
                seen.add(d)
                idx = next(i for i, c in enumerate(picked) if d in (c.get("text") or ""))
                found.append({"name": d, "kind": "病名", "chunk": idx,
                              "title": picked[idx].get("title", "")})
        return found[:limit]

    def chunk_of(self, cid):
        return self._kb_index().get(cid, {})


class ConsultState:
    """多轮会话的假设账本：记录上一轮各假设的支持度，用来约束「越问越像重症」。"""

    def __init__(self):
        self.prev = {}         # name -> (support, n_main, n_tp, round)
        self.round = 0

    def observe(self, cands):
        """返回带本轮变化标记的候选；证据没增加却大幅上涨的支持度会被压住。"""
        self.round += 1
        out = []
        for c in cands:
            key = c["name"]
            p = self.prev.get(key)
            c = dict(c)
            c["n_main_now"], c["n_tp_now"] = c["n_main"], c["n_tp"]
            if p:
                d_sup = c["support"] - p[0]
                d_ev = (c["n_main"] + c["n_tp"]) - (p[1] + p[2])
                if d_sup > 0.20 and d_ev <= 0:
                    c["support_clamped"] = round(p[0] + 0.05, 3)
                    c["flag"] = "本轮未新增主症/舌脉证据，支持度不因追问而抬高"
                    c["support"] = c["support_clamped"]
                elif d_ev > 0:
                    c["flag"] = f"本轮新增 {d_ev} 条证据"
                elif d_sup < -0.05:
                    c["flag"] = "证据被削弱"
                else:
                    c["flag"] = "与上轮持平"
            else:
                c["flag"] = "首次出现"
            self.prev[key] = (c["support"], c["n_main"], c["n_tp"], self.round)
            out.append(c)
        return out


if __name__ == "__main__":
    R = ReasonLayer()
    print("证型条目", len(R.entries), "｜禁忌药对（展开）", R.n_pairs())
    demo = "咳嗽三天，痰白清稀，怕冷，没有发热，舌淡苔薄白，脉浮紧"
    res = R.differentiate(demo)
    print("\n输入：", demo)
    for c in res["candidates"]:
        print(f"- {c['name']} 支持度{c['support']:.2f} 主症{c['hit_main']} 舌脉{c['hit_tp']}"
              f" 缺{c['missing_main']}/{c['missing_tp']} 病{c['diseases']} 出处{c['chunk_id']}")
    print("是否足够判断：", res["sufficient"], res["note"])
    print("\n禁忌扫描：甘草+甘遂 →", R.scan_contra("甘草与甘遂同用"))
