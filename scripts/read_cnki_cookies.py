"""读取 Edge 已登录的知网 Cookie，导出为 requests 可用的 dict。
仅读取本机 Edge profile，不做任何写入。
"""
import base64
import json
import sqlite3
import tempfile
from pathlib import Path

import win32crypt
import win32file
from Crypto.Cipher import AES


def copy_locked_file(src: Path, dst: Path):
    """用共享读标志复制被 Edge 占用的数据库文件。"""
    hsrc = win32file.CreateFile(
        str(src),
        win32file.GENERIC_READ,
        win32file.FILE_SHARE_READ | win32file.FILE_SHARE_WRITE | win32file.FILE_SHARE_DELETE,
        None,
        win32file.OPEN_EXISTING,
        0,
        None,
    )
    hdst = win32file.CreateFile(
        str(dst), win32file.GENERIC_WRITE, 0, None, win32file.CREATE_ALWAYS, 0, None
    )
    try:
        while True:
            hr, buf = win32file.ReadFile(hsrc, 1024 * 1024)
            if buf:
                win32file.WriteFile(hdst, buf)
            if hr != 0 or len(buf) < 1024 * 1024:
                break
    finally:
        hsrc.Close()
        hdst.Close()

EDGE_USER_DATA = Path(r"C:\Users\24706\AppData\Local\Microsoft\Edge\User Data")
LOCAL_STATE = EDGE_USER_DATA / "Local State"
COOKIES_DB = EDGE_USER_DATA / "Default" / "Network" / "Cookies"


def get_aes_key():
    state = json.loads(LOCAL_STATE.read_text(encoding="utf-8"))
    key_b64 = state["os_crypt"]["encrypted_key"]
    raw = base64.b64decode(key_b64)
    assert raw[:5] == b"DPAPI", raw[:5]
    return win32crypt.CryptUnprotectData(raw[5:], None, None, None, 0)[1]


def decrypt_cookie(encrypted: bytes, key: bytes) -> str:
    if not encrypted:
        return ""
    if encrypted[:3] in (b"v10", b"v11"):
        nonce, blob, tag = encrypted[3:15], encrypted[15:-16], encrypted[-16:]
        return AES.new(key, AES.MODE_GCM, nonce=nonce).decrypt(blob + tag).decode("utf-8")
    # 老版本 DPAPI
    return win32crypt.CryptUnprotectData(encrypted, None, None, None, 0)[1].decode("utf-8")


def main():
    key = get_aes_key()
    # Edge 运行时数据库被锁，用共享读复制到临时文件再解析
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "Cookies"
        copy_locked_file(COOKIES_DB, tmp)
        # 一并复制 WAL 以拿到最新 Cookie
        wal = COOKIES_DB.with_name(COOKIES_DB.name + "-wal")
        if wal.exists():
            copy_locked_file(wal, tmp.with_name(tmp.name + "-wal"))
        con = sqlite3.connect(str(tmp))
        rows = con.execute(
            "SELECT host_key, name, encrypted_value FROM cookies WHERE host_key LIKE '%cnki.net%'"
        ).fetchall()
        con.close()

    cookies = {}
    for host, name, enc in rows:
        val = decrypt_cookie(enc, key)
        cookies[name] = val
    print(f"找到 {len(rows)} 条 cnki.net Cookie，去重后 {len(cookies)} 个")
    print("Cookie 名称:", ", ".join(sorted(cookies.keys())))
    out = Path(r"D:\tcm-ft\_work_cnki_cookies.json")
    out.write_text(json.dumps(cookies, ensure_ascii=False, indent=2), encoding="utf-8")
    print("已保存:", out)


if __name__ == "__main__":
    main()
