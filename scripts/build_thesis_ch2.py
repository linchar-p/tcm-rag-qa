"""按学院《毕业设计（样例）.doc》格式规范生成论文第2章 Word 稿。

用法：venv/Scripts/python.exe scripts/build_thesis_ch2.py
输入：docs/论文正文/第2章_相关技术与理论基础.md
输出：docs/论文正文/第2章_相关技术与理论基础.docx
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_thesis_ch1 as b

b.MD = os.path.join(b.BASE, "docs", "论文正文", "第2章_相关技术与理论基础.md")
b.OUT = os.path.join(b.BASE, "docs", "论文正文", "第2章_相关技术与理论基础.docx")

if __name__ == "__main__":
    b.main()
