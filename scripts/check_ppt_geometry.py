# -*- coding: utf-8 -*-
"""几何检查：新增页元素是否越界/重叠（无 LibreOffice 环境下用坐标推断版式问题）"""
import sys
from pptx import Presentation

PATH = r"C:\Users\24706\Desktop\文献精读与改进方案_完整版_2026-11-02.pptx"
p = Presentation(PATH)
W, H = p.slide_width / 12700, p.slide_height / 12700
print(f"页面尺寸 {W:.0f} x {H:.0f} pt，共 {len(p.slides)} 页\n")

TARGETS = [int(a) for a in sys.argv[1:]] or [8, 9, 10, 11]
for pno in TARGETS:
    s = p.slides[pno - 1]
    print(f"===== p{pno} =====")
    issues = []
    boxes = []
    for sh in s.shapes:
        if sh.shape_type == 13:      # picture
            continue
        x, y = sh.left / 12700, sh.top / 12700
        w, h = sh.width / 12700, sh.height / 12700
        t = (sh.text_frame.text.strip() if sh.has_text_frame else "")
        if x < -1 or y < -1 or x + w > W + 1 or y + h > H + 1:
            issues.append(f"  [越界] x={x:.0f} y={y:.0f} w={w:.0f} h={h:.0f} :: {t[:40]}")
        if t:
            boxes.append((x, y, w, h, t))
    # 文本框重叠检测（只查有文字的）
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            ox = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
            oy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
            if ox > 8 and oy > 8:
                area = ox * oy
                if area > 400:
                    issues.append(
                        f"  [重叠 {area:.0f}pt²] 「{a[4][:26]}」× 「{b[4][:26]}」")
    if issues:
        print("\n".join(issues[:14]))
    else:
        print("  无越界/重叠问题")
    # 列出所有文字块供人工核对
    print("  --- 文本块 ---")
    for x, y, w, h, t in sorted(boxes, key=lambda z: (z[1], z[0])):
        print(f"   x={x:4.0f} y={y:4.0f} w={w:4.0f} h={h:3.0f} :: {t[:56]}")
    print()
