# -*- coding: utf-8 -*-
"""历史记录持久化模块（交互层）。

职责：把每次问答的问题、答案与参考来源写入本地 SQLite 数据库，
      并支持按关键词、日期范围检索以及清空，供 Web 界面「历史记录」页调用。
设计依据：中医临床辅助系统需具备可追溯的人机协同记录[11]，
          医学大模型应用需保留交互证据以应对可解释性与滥用风险[8]。

运行：本模块只依赖 Python 标准库，不加载任何模型，可独立测试：
      D:/tcm-ft/venv/Scripts/python.exe D:/tcm-ft/scripts/chat_history.py
"""
import os
import sqlite3
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE, "outputs", "history", "chat_history.db")

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS chat_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT    NOT NULL,
    created_at  TEXT    NOT NULL,
    question    TEXT    NOT NULL,
    answer      TEXT    NOT NULL,
    sources     TEXT    NOT NULL DEFAULT ''
)
"""


def connect(db_path=DB_PATH):
    """打开（必要时初始化）数据库连接。"""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(CREATE_SQL)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_created ON chat_history(created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_history(session_id)")
    conn.commit()
    return conn


def add_record(question, answer, sources="", session_id="default", db_path=DB_PATH):
    """写入一条问答记录，返回自增主键。"""
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO chat_history(session_id, created_at, question, answer, sources) "
            "VALUES (?, ?, ?, ?, ?)",
            (session_id, created, question, answer, sources),
        )
        return cur.lastrowid


def query_history(keyword="", start_date="", end_date="", limit=50, db_path=DB_PATH):
    """检索历史记录，按时间倒序返回 list[dict]。

    keyword   : 在问题、答案与来源字段中做模糊匹配（LIKE），为空表示不过滤。
    start_date: 起始日期 YYYY-MM-DD（含当日）。
    end_date  : 结束日期 YYYY-MM-DD（含当日）。
    """
    clauses, params = [], []
    if keyword and keyword.strip():
        kw = "%" + keyword.strip() + "%"
        clauses.append("(question LIKE ? OR answer LIKE ? OR sources LIKE ?)")
        params.extend([kw, kw, kw])
    if start_date and start_date.strip():
        clauses.append("created_at >= ?")
        params.append(start_date.strip() + " 00:00:00")
    if end_date and end_date.strip():
        clauses.append("created_at <= ?")
        params.append(end_date.strip() + " 23:59:59")
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    sql = ("SELECT id, session_id, created_at, question, answer, sources "
           "FROM chat_history" + where + " ORDER BY created_at DESC, id DESC LIMIT ?")
    params.append(int(limit))
    with connect(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def count_records(db_path=DB_PATH):
    """返回当前记录总数，供界面显示。"""
    with connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM chat_history").fetchone()[0]


def clear_history(db_path=DB_PATH):
    """清空全部历史记录，返回删除行数。"""
    with connect(db_path) as conn:
        cur = conn.execute("DELETE FROM chat_history")
        return cur.rowcount


def format_records(records, max_answer=140):
    """把检索结果格式化为 Markdown，便于在 Gradio 中展示。"""
    if not records:
        return "暂无历史记录，或没有匹配的检索结果。"
    out = []
    for r in records:
        ans = r["answer"].replace("\n", " ")
        if len(ans) > max_answer:
            ans = ans[:max_answer] + "…"
        out.append(
            "### {created}  ·  会话 {sid}  ·  记录 #{id}\n\n"
            "**问题**：{q}\n\n**答案（摘要）**：{a}\n\n**参考来源**：{s}\n"
            .format(created=r["created_at"], sid=r["session_id"], id=r["id"],
                    q=r["question"], a=ans, s=r["sources"] or "—")
        )
    return "\n\n".join(out)


if __name__ == "__main__":
    import tempfile
    tmp = os.path.join(tempfile.gettempdir(), "chat_history_selftest.db")
    if os.path.exists(tmp):
        os.remove(tmp)
    rid = add_record("测试问题：四君子汤组成？", "测试答案：人参、白术、茯苓、甘草。",
                     "教材·方剂学", db_path=tmp)
    add_record("测试问题：黄芪功效？", "测试答案：补气升阳。", "药典·黄芪", db_path=tmp)
    assert count_records(tmp) == 2
    assert len(query_history(keyword="四君子汤", db_path=tmp)) == 1
    today = datetime.now().strftime("%Y-%m-%d")
    assert len(query_history(start_date=today, end_date=today, db_path=tmp)) == 2
    assert len(query_history(keyword="不存在的词", db_path=tmp)) == 0
    print("chat_history 自测通过：写入/检索/日期过滤/计数均正常，测试记录 id =", rid)
    print("正式数据库路径：", DB_PATH)
