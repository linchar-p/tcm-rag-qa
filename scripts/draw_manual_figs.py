# -*- coding: utf-8 -*-
"""绘制《用户手册》插图（全部按当前界面源码与 2026-12-22 实测截图生成）。

产物：
  outputs/figs/fig_manual_首页标注.png   真实首页截图 + 功能分区编号
  outputs/figs/fig_manual_操作流程.png   一次完整问答的用户操作流程
  outputs/figs/fig_manual_历史记录页.png 历史记录页组成示意（按 web_demo.py 控件绘制）
注：图 2、图 3 的图幅宽度控制在 8.6 英寸左右，使插入 Word（15.5 cm）后字号仍可读。
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
from PIL import Image, ImageDraw, ImageFont

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "outputs", "figs")
os.makedirs(OUT, exist_ok=True)

C_PANEL_FC = "#F7FAFD"
C_PANEL_EC = "#B4C9DF"
C_BOX_FC = "#DCE9F6"
C_BOX_EC = "#2E5C8A"
C_KEY_FC = "#C8DDF2"
C_WARN_FC = "#FCEBD5"
C_WARN_EC = "#C98A2E"
C_OK_FC = "#E4EEE4"
C_OK_EC = "#5E8A5E"
C_TEXT = "#16283C"
C_ARROW = "#3E6288"
C_RED = "#B3453F"

# ---------------------------------------------------------------- 图 1 首页标注
SRC = os.path.join(BASE, "outputs", "部署验证_2026-12-22", "页面首页截图.png")
im = Image.open(SRC).convert("RGB")
W, H = im.size
LEG_H = 250
canvas = Image.new("RGB", (W, H + LEG_H), "white")
canvas.paste(im, (0, 0))
d = ImageDraw.Draw(canvas)
F_NUM = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 30)
F_NUM2 = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 24)
F_TXT = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 22)
F_HEAD = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 25)

# (编号, 圆心 x, 圆心 y)：左列标在左侧留白，右列标在右侧留白，不压界面文字
MARKS = [
    ("1", 78, 78), ("2", 78, 180), ("3", 78, 300), ("4", 78, 690),
    ("5", 78, 810), ("6", 78, 945), ("7", 1368, 300), ("8", 1368, 830),
]
for num, cx, cy in MARKS:
    r = 21
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#1E4E79", outline="white", width=3)
    bbox = d.textbbox((0, 0), num, font=F_NUM)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((cx - tw / 2 - bbox[0], cy - th / 2 - bbox[1] - 1), num, font=F_NUM, fill="white")

LEGEND = [
    ("1", "顶部横幅：系统名称、生成器版本与检索方式"),
    ("2", "三个标签页：智能问答 / 历史记录 / 系统说明"),
    ("3", "问答记录区：按「问 → 答」顺序逐轮追加显示"),
    ("4", "输入区：问题输入框、发送、清空"),
    ("5", "参考依据：本次实际使用的 top5 知识块卡片"),
    ("6", "推理依据：分诊提示、配伍禁忌、证候方向、逐句溯源"),
    ("7", "右侧栏：系统说明、使用边界、技术口径"),
    ("8", "示例问题：点击即可填入输入框"),
]
y0 = H + 22
d.text((40, y0), "图面编号说明", font=F_HEAD, fill="#1E4E79")
for i, (num, txt) in enumerate(LEGEND):
    col, row = i % 2, i // 2
    x, y = 40 + col * 700, y0 + 44 + row * 42
    d.ellipse([x, y + 2, x + 28, y + 30], fill="#1E4E79")
    d.text((x + 8, y + 1), num, font=F_NUM2, fill="white")
    d.text((x + 40, y + 1), txt, font=F_TXT, fill=C_TEXT)
p1 = os.path.join(OUT, "fig_manual_首页标注.png")
canvas.save(p1)
print("saved", p1, canvas.size)


def box(ax, x0, y0, x1, y1, fc=C_BOX_FC, ec=C_BOX_EC, r=0.9):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0,
                                boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=1.2, zorder=2))


def step_box(ax, x0, y0, x1, y1, title, body, fc, ec, fs_t=11.0, fs_b=9.2):
    box(ax, x0, y0, x1, y1, fc=fc, ec=ec)
    ax.text((x0 + x1) / 2, y1 - 5.6, title, ha="center", va="center", fontsize=fs_t,
            fontweight="bold", color=C_TEXT, zorder=3)
    ax.text((x0 + x1) / 2, y0 + (y1 - y0 - 9.5) / 2 + 0.4, body, ha="center", va="center",
            fontsize=fs_b, color=C_TEXT, linespacing=1.5, zorder=3)


def arrow(ax, x0, y0, x1, y1, ls="-", color=C_ARROW):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>",
                                 mutation_scale=12, color=color, lw=1.4,
                                 linestyle=ls, zorder=4, shrinkA=1, shrinkB=1))


# ---------------------------------------------------------------- 图 2 操作流程
fig, ax = plt.subplots(figsize=(8.6, 5.3), dpi=220)
ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

ax.add_patch(FancyBboxPatch((1.5, 1.5), 97, 97, boxstyle="round,pad=0,rounding_size=1.2",
                            fc=C_PANEL_FC, ec=C_PANEL_EC, lw=1.0, zorder=0))
ax.text(50, 94.0, "一次完整问答的用户操作流程", ha="center", fontsize=13.0,
        fontweight="bold", color=C_TEXT)

bw, gap, x = 19.4, 4.6, 4.7
r1y0, r1y1 = 61, 84
steps1 = [
    ("① 启动服务", "双击 start_web.bat\n等待 1~2 分钟", C_OK_FC, C_OK_EC),
    ("② 打开浏览器", "127.0.0.1:7860\n看到三个标签", C_OK_FC, C_OK_EC),
    ("③ 选择标签", "默认「智能问答」\n右侧有示例问题", C_BOX_FC, C_BOX_EC),
    ("④ 输入并提交", "按 Enter 或「发送」\n约等 10~15 秒", C_KEY_FC, C_BOX_EC),
]
for i, (title, body, fc, ec) in enumerate(steps1):
    x0 = x + i * (bw + gap)
    step_box(ax, x0, r1y0, x0 + bw, r1y1, title, body, fc, ec)
    if i < 3:
        arrow(ax, x0 + bw + 0.4, (r1y0 + r1y1) / 2, x0 + bw + gap - 0.4, (r1y0 + r1y1) / 2)

x_last = x + 3 * (bw + gap) + bw
arrow(ax, x_last - 5, r1y0 - 0.5, x_last - 5, 54.8)
ax.text(x_last - 7.2, 57.8, "读结果", ha="right", va="center", fontsize=9.2, color=C_ARROW)

r2y0, r2y1 = 30, 53
steps2 = [
    ("⑤ 先看分诊", "有红旗征先就医\nL1 立即拨打 120", C_WARN_FC, C_WARN_EC),
    ("⑥ 再读答案", "问答记录逐轮显示\n实测 174~251 字", C_BOX_FC, C_BOX_EC),
    ("⑦ 核对依据", "top5 来源卡片\n块号与溯源一致", C_OK_FC, C_OK_EC),
    ("⑧ 查看推理", "禁忌 · 证候方向\n逐句溯源 n/m 句", C_KEY_FC, C_BOX_EC),
]
for i, (title, body, fc, ec) in enumerate(steps2):
    col = 3 - i
    x0 = x + col * (bw + gap)
    step_box(ax, x0, r2y0, x0 + bw, r2y1, title, body, fc, ec)
    if i < 3:
        arrow(ax, x0 - 0.4, (r2y0 + r2y1) / 2, x0 - gap + 0.4, (r2y0 + r2y1) / 2)

ax.add_patch(FancyBboxPatch((x, 4.2), 100 - 2 * x + 2.2, 18.5, boxstyle="round,pad=0,rounding_size=0.9",
                            fc="#EEF4FA", ec="#B4C9DF", lw=1.0, zorder=1))
ax.text(50, 19.0, "补充说明", ha="center", fontsize=10.6, fontweight="bold", color="#1E4E79")
ax.text(50, 11.9,
        "· 每次提问自动写入历史库；「历史记录」页可查询、导出 CSV 或清空。\n"
        "· 「清空」只清当前对话显示；清空全部历史不可恢复，操作前先导出。",
        ha="center", va="center", fontsize=9.4, color=C_TEXT, linespacing=1.55)

p2 = os.path.join(OUT, "fig_manual_操作流程.png")
fig.savefig(p2, facecolor="white", bbox_inches="tight", pad_inches=0.05)
plt.close(fig)
print("saved", p2)

# ---------------------------------------------------------------- 图 3 历史记录页示意
fig, ax = plt.subplots(figsize=(8.6, 5.5), dpi=220)
ax.set_xlim(0, 100); ax.set_ylim(0, 106); ax.axis("off")

ax.text(50, 103.8, "历史记录页组成示意（按当前界面控件绘制，非截图）", ha="center",
        fontsize=12.4, fontweight="bold", color=C_TEXT)
ax.add_patch(FancyBboxPatch((2, 21.5), 96, 79.0, boxstyle="round,pad=0,rounding_size=1.0",
                            fc="white", ec="#B4C9DF", lw=1.2, zorder=0))

# 历史概况卡片
box(ax, 5, 84.5, 95, 97.0, fc="#F7FAFD", ec="#D5E2EF", r=0.8)
ax.text(8, 93.8, "历史概况", fontsize=11.2, fontweight="bold", color="#1E4E79")
ax.text(8, 89.6, "累计 1 条问答记录 · 今日 1 条", fontsize=9.8, color=C_TEXT)
db_path = "数据库：" + "D:" + chr(92) + "tcm-ft" + chr(92) + "outputs" + chr(92) + "history" + chr(92) + "chat_history.db"
ax.text(8, 86.0, db_path, fontsize=8.0, color="#63758A")

# 三个输入框
labels = ["关键词（匹配问题 / 答案 / 来源）", "起始日期", "结束日期"]
ph = ["如：四君子汤", "YYYY-MM-DD，留空不限", "YYYY-MM-DD，留空不限"]
xs = [(5, 43), (45, 69), (71, 95)]
for (x0, x1), lab, phtxt in zip(xs, labels, ph):
    ax.text(x0, 80.3, lab, fontsize=9.0, color=C_TEXT)
    ax.add_patch(FancyBboxPatch((x0, 73.8), x1 - x0, 5.0, boxstyle="round,pad=0,rounding_size=0.5",
                                fc="#F3F5F8", ec="#D5DEE8", lw=1.0, zorder=2))
    ax.text(x0 + 1.4, 76.3, phtxt, fontsize=8.4, color="#8C9AAA", va="center")

# 四个按钮
btns = ["查询历史", "最近 20 条", "导出 CSV", "清空全部历史"]
bx = [5, 27, 48.5, 70]
bw2 = [19, 19, 19, 25]
for x0, w, t in zip(bx, bw2, btns):
    fc = "#2D6DB0" if t == "查询历史" else ("#FBEDEC" if t.startswith("清空") else "#FFFFFF")
    ec = "#2D6DB0" if t == "查询历史" else ("#C97B75" if t.startswith("清空") else "#C9D4DF")
    tc = "white" if t == "查询历史" else (C_RED if t.startswith("清空") else C_TEXT)
    ax.add_patch(FancyBboxPatch((x0, 64.6), w, 5.4, boxstyle="round,pad=0,rounding_size=0.6",
                                fc=fc, ec=ec, lw=1.1, zorder=2))
    ax.text(x0 + w / 2, 67.3, t, ha="center", va="center", fontsize=9.6, color=tc, zorder=3)

# 表格
tx0, tx1, ty0, ty1 = 5, 95, 35.5, 60.5
ax.add_patch(Rectangle((tx0, ty0), tx1 - tx0, ty1 - ty0, fc="white", ec="#B4C9DF", lw=1.1, zorder=2))
cols = [("时间", 17), ("问题", 16), ("答案摘要", 39), ("参考来源", 18)]
cx = tx0
ax.add_patch(Rectangle((tx0, ty1 - 5.2), tx1 - tx0, 5.2, fc="#EEF3F9", ec="#B4C9DF", lw=1.0, zorder=3))
for name, w in cols:
    ax.text(cx + 1.4, ty1 - 2.6, name, fontsize=9.6, fontweight="bold", color=C_TEXT, va="center", zorder=4)
    if cx > tx0:
        ax.plot([cx, cx], [ty0, ty1], color="#DCE4ED", lw=0.8, zorder=3)
    cx += w
row = ["2026-12-22 11:14", "人参的功效", "人参味甘、微苦，性微温…具有大补元气…", "教材·中药学·人参"]
cx = tx0
for t, (name, w) in zip(row, cols):
    ax.text(cx + 1.4, 49.0, t, fontsize=8.4, color="#3C5064", va="center", zorder=4)
    cx += w
ax.text(tx0 + 1.4, 40.5, "（按时间倒序逐行排列；答案列只显示前 120 字）", fontsize=8.4, color="#8C9AAA", va="center")

# 状态栏 + 导出文件
ax.text(5, 30.5, "状态栏：共匹配 N 条记录（最多显示 50 条）。", fontsize=8.8, color="#3C5064")
ax.add_patch(FancyBboxPatch((5, 23.3), 36, 4.6, boxstyle="round,pad=0,rounding_size=0.5",
                            fc="#F3F5F8", ec="#D5DEE8", lw=1.0, zorder=2))
ax.text(7, 25.6, "导出文件：历史记录导出.csv", fontsize=8.6, color="#3C5064", va="center")

# 底部要点（仅保留三条最易误操作的）
ax.add_patch(FancyBboxPatch((2, 0.8), 96, 18.2, boxstyle="round,pad=0,rounding_size=1.0",
                            fc="#EEF4FA", ec="#B4C9DF", lw=1.0, zorder=1))
ax.text(5, 15.8, "操作要点", fontsize=10.4, fontweight="bold", color="#1E4E79")
notes = [
    "· 关键词匹配问题 / 答案 / 来源；日期格式必须 YYYY-MM-DD，留空不限。",
    "· 「查询历史」最多显示 50 条；「导出 CSV」含全部记录（答案为前 120 字摘要）。",
    "· 「最近 20 条」不受筛选影响；「清空全部历史」不可恢复，操作前先导出。",
]
for i, line in enumerate(notes):
    ax.text(5, 11.8 - i * 3.3, line, fontsize=8.8, color=C_TEXT, va="center")

p3 = os.path.join(OUT, "fig_manual_历史记录页.png")
fig.savefig(p3, facecolor="white", bbox_inches="tight", pad_inches=0.05)
plt.close(fig)
print("saved", p3)
