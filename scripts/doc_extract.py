# -*- coding: utf-8 -*-
"""Word 97-2003 (.doc) 文本提取：OLE2 复合文档 + FIB + Piece Table。
纯 olefile 实现，不依赖 Word/LibreOffice。
"""
import struct, olefile


def _read_streams(path):
    if not olefile.isOleFile(path):
        return None
    ole = olefile.OleFileIO(path)
    streams = {}
    for name in ("WordDocument", "1Table", "0Table"):
        if ole.exists(name):
            streams[name] = ole.openstream(name).read()
    ole.close()
    return streams


def extract_doc_text(path):
    """返回纯文本；失败返回空串。"""
    try:
        st = _read_streams(path)
        if not st or "WordDocument" not in st:
            return ""
        doc = st["WordDocument"]
        if len(doc) < 0x200:
            return ""
        flags = struct.unpack_from("<H", doc, 0x000A)[0]
        table_name = "1Table" if (flags & 0x0200) else "0Table"
        if table_name not in st:
            table_name = "0Table" if "0Table" in st else "1Table"
        if table_name not in st:
            return ""
        table = st[table_name]

        fcClx, lcbClx = struct.unpack_from("<LL", doc, 0x01A2)
        if lcbClx == 0 or fcClx + lcbClx > len(table):
            # 退化：用 fcMin/fcMac 连续取文本
            fcMin = struct.unpack_from("<L", doc, 0x0018)[0]
            fcMac = struct.unpack_from("<L", doc, 0x001C)[0]
            if fcMac > fcMin and fcMac <= len(doc):
                raw = doc[fcMin:fcMac]
                return raw.decode("utf-16-le", errors="ignore")
            return ""
        clx = table[fcClx:fcClx + lcbClx]

        # 跳过 Prc 项（0x01）
        i = 0
        while i < len(clx) and clx[i] == 0x01:
            cb = struct.unpack_from("<H", clx, i + 1)[0]
            i += 3 + cb
        if i >= len(clx) or clx[i] != 0x02:
            return ""
        lcb = struct.unpack_from("<L", clx, i + 1)[0]
        plc = clx[i + 5:i + 5 + lcb]
        n = (len(plc) - 4) // 12
        if n <= 0:
            return ""
        cps = list(struct.unpack_from("<%dL" % (n + 1), plc, 0))
        out = []
        base = 4 * (n + 1)
        for k in range(n):
            off = base + k * 8
            fc = struct.unpack_from("<L", plc, off + 2)[0]
            cch = cps[k + 1] - cps[k]
            if cch <= 0:
                continue
            if fc & 0x40000000:            # 压缩存储（单字节）
                real = (fc & 0x3FFFFFFF) // 2
                out.append(doc[real:real + cch].decode("cp1252", errors="ignore"))
            else:
                real = fc & 0x3FFFFFFF
                out.append(doc[real:real + cch * 2].decode("utf-16-le", errors="ignore"))
        return "".join(out)
    except Exception:
        return ""


def clean_text(s):
    if not s:
        return ""
    s = s.replace("\x00", "").replace("\r", "\n")
    s = "".join(ch for ch in s if ch == "\n" or ord(ch) >= 32)
    lines = [ln.strip() for ln in s.split("\n")]
    lines = [ln for ln in lines if ln]
    out, prev = [], None
    for ln in lines:
        if ln != prev:
            out.append(ln)
        prev = ln
    return "\n".join(out)
