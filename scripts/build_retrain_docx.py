# -*- coding: utf-8 -*-
"""把生成器重训实验记录 Markdown 组装成 Word（封面+正文+图片+页码）。
用 editor_sdk 分块插入（长文档一次性插入会失败）。
"""
import json, os, re, subprocess, time

SKILL = r"D:/workbuddy/resources/app.asar.unpacked/resources/plugins/workbuddy-builtin/skills/workbuddy-local-office-edit"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "outputs", "retrain_r1", "experiment_log_draft.md")
COVER = os.path.join(BASE, "outputs", "retrain_r2", "cover.md")
TMP = os.path.join(BASE, "outputs", "retrain_r2", "_chunk.md")
OUT_DOCX = r"C:/Users/24706/Desktop/生成器重训实验记录_R1塌缩修复_R2依据增强_2026-11-23.docx"
FILE_ID = "retrain_log_%d" % int(time.time())


def call(tool, args, parse=False):
    r = subprocess.run(
        ["python3", "edsdk.py", "call", tool, "--json", json.dumps(args, ensure_ascii=False)],
        cwd=SKILL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = r.stdout.strip()
    if parse:
        m = re.search(r"\{.*\}", out, re.S)
        if m:
            return json.loads(m.group(0))
    return out


def insert_md(idx, text):
    with open(TMP, "w", encoding="utf-8") as f:
        f.write(text)
    r = call("doc_insert_markdown", {"file_id": FILE_ID, "idx": idx,
                                     "markdown": "file://" + TMP.replace("\\", "/")}, parse=True)
    pos = r.get("position") if isinstance(r, dict) else None
    if pos is None:
        raise RuntimeError("insert failed: " + str(r)[:300])
    return pos


def chunks(text, max_chars=3500):
    parts = re.split(r"(?m)^(?=## )", text)
    out, buf = [], ""
    for p in parts:
        if len(buf) + len(p) > max_chars and buf:
            out.append(buf); buf = ""
        buf += p
    if buf: out.append(buf)
    return out


def main():
    print("create_doc:", call("create_doc", {"file_id": FILE_ID})[:100])
    pos = 0
    # 封面
    if os.path.exists(COVER):
        pos = insert_md(pos, open(COVER, encoding="utf-8").read())
        call("doc_insert_page_break", {"file_id": FILE_ID, "idx": pos})
        # 分页后位置需要重新获取
        r = call("doc_get_last_operable_pos", {"file_id": FILE_ID}, parse=True)
        pos = r.get("position", pos) if isinstance(r, dict) else pos

    body = open(SRC, encoding="utf-8").read()
    cs = chunks(body)
    print("body chunks:", len(cs), [len(c) for c in cs])
    for i, c in enumerate(cs):
        pos = insert_md(pos, c)
        print("  inserted", i + 1, "pos", pos)

    # 页眉页码
    call("doc_insert_header", {"file_id": FILE_ID, "section_index": 0,
                               "text": "生成器重训实验记录 · 基于 RAG 的中医药知识智能问答系统"})
    call("doc_set_page_number", {"file_id": FILE_ID, "section_index": 0, "position": "center",
                                 "skip_first_page": True})
    print("save:", call("save_file", {"file_id": FILE_ID, "file_path": OUT_DOCX})[:150])
    print("SAVED", OUT_DOCX, os.path.getsize(OUT_DOCX) if os.path.exists(OUT_DOCX) else "MISSING")


if __name__ == "__main__":
    main()
