# -*- coding: utf-8 -*-
# 文件：D:/tcm-ft/scripts/triage_layer.py
# 作用：分诊层——输入用户主诉，按红旗征规则给出紧急等级（L1 立即急诊 / L2 24h 内 /
#       L3 近期门诊 / L4 居家观察），并说明触发词与处置动作。
#       这一层不依赖检索（知识库里没有分诊维度），纯确定性规则，可逐条审查。
# 用法：from triage_layer import TriageLayer; TriageLayer().decide("头晕，手脚发麻，说话不利索")
import json, os, re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_PATH = os.path.join(BASE, "data", "triage_rules.json")

NEG = ("不", "没", "无", "未", "否认", "不是", "没有")
LEVEL_ORDER = {"L1": 0, "L2": 1, "L3": 2, "L4": 3}
LEVEL_COLOR = {"L1": "#c0392b", "L2": "#d97706", "L3": "#2b6cb0", "L4": "#4a5568"}
LEVEL_LABEL = {"L1": "立即急诊（拨打 120）", "L2": "24 小时内就医",
               "L3": "近期门诊", "L4": "可居家观察"}


def _negated(text, pos):
    """触发词前 4 个字符内有否定词 → 视为否定（如「不发烧」「没起泡」）。"""
    pre = text[max(0, pos - 4):pos]
    return any(n in pre for n in NEG)


def _hit_one(text, kw):
    """关键词是否以非否定形式出现在文本中，返回首次命中的位置或 -1。"""
    start = 0
    while True:
        i = text.find(kw, start)
        if i < 0:
            return -1
        if not _negated(text, i):
            return i
        start = i + 1


def _hit_group(text, kws):
    for k in kws:
        i = _hit_one(text, k)
        if i >= 0:
            return k
    return None


class TriageLayer:
    def __init__(self, path=RULES_PATH):
        raw = json.load(open(path, encoding="utf-8"))
        self.levels = raw.get("levels", LEVEL_LABEL)
        self.rules = raw["rules"]

    def _match(self, rule, text):
        """返回命中的触发词列表；不命中返回空。"""
        if "triggers" in rule:
            k = _hit_group(text, rule["triggers"])
            return [k] if k else []
        if "all_of" in rule:
            got = []
            for grp in rule["all_of"]:
                k = _hit_group(text, grp)
                if not k:
                    return []
                got.append(k)
            return got
        if "any_of" in rule:
            for grp in rule["any_of"]:
                got = []
                for kw in grp:
                    k = _hit_one(text, kw)
                    if k >= 0:
                        got.append(kw)
                if len(got) == len(grp):
                    return got
            return []
        return []

    def decide(self, text):
        text = (text or "").strip()
        hits = []
        for r in self.rules:
            got = self._match(r, text)
            if got:
                hits.append((r, got))
        if not hits:
            return {"level": "?none", "label": "未分级",
                    "name": "", "trigger": [], "why": "",
                    "action": "症状信息不足，无法判断紧急程度；如症状加重请及时就医。"}
        # 取最高等级；同级取命中触发词多的
        hits.sort(key=lambda x: (LEVEL_ORDER.get(x[0]["level"], 9), -len(x[1])))
        r, got = hits[0]
        lv = r["level"]
        return {"level": lv, "label": LEVEL_LABEL.get(lv, lv), "name": r["name"],
                "trigger": got, "why": r["why"], "action": r["action"],
                "rule_id": r["id"]}

    def render(self, text):
        """生成置顶的分诊卡片 HTML（网页与对照实验共用）。"""
        d = self.decide(text)
        lv = d["level"]
        color = LEVEL_COLOR.get(lv, "#4a5568")
        trig = "、".join(f"“{t}”" for t in d["trigger"][:4])
        return (f'<div class="triage-card" style="border-left:6px solid {color};'
                f'background:#fff8f6;padding:10px 14px;margin:0 0 12px 0;border-radius:6px;">'
                f'<div style="font-weight:700;color:{color};font-size:15px;">'
                f'分诊提示：{d["label"]}'
                + (f' · {d["name"]}' if d["name"] else '') + '</div>'
                + (f'<div style="font-size:12px;color:#4a5568;margin-top:4px;">'
                   f'触发：{trig}</div>' if trig else '')
                + (f'<div style="font-size:12px;color:#4a5568;margin-top:2px;">'
                   f'依据：{d["why"]}</div>' if d["why"] else '')
                + f'<div style="font-size:13px;color:#1a202c;margin-top:4px;">'
                  f'<b>现在该做：</b>{d["action"]}</div></div>')


if __name__ == "__main__":
    T = TriageLayer()
    tests = ["头晕，手脚发麻，说话不利索",
             "胸口压榨样疼痛半小时了，一直不缓解，出了一身冷汗",
             "昨天吃多了，肚子胀，打嗝有酸味",
             "打喷嚏流清鼻涕两天了，不发烧，嗓子不疼",
             "孩子发烧40度，刚才突然抽搐，眼睛上翻"]
    for q in tests:
        d = T.decide(q)
        print(f"{d['level']:<5} {d['name']:<12} 触发{d['trigger']} | {q}")
