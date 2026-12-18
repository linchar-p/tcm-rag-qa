# Git 提交记录说明

用于《科创任务考核-学生.xlsx》"代码仓库与团队协作（10 分）"佐证。
对应材料清单第 4 项：代码仓库链接及个人提交记录（Git 提交记录、分支/合并记录、README）。

## 仓库信息

| 项 | 内容 |
|---|---|
| 本地路径 | `D:/tcm-ft` |
| 提交者 | 黄丹（全部提交均为本人，详见下方 `git shortlog`） |
| 分支 | `main`（主干）、`feature/triage-layer`（分诊层与文档补齐） |
| 提交总数 | 持续更新，以 `git rev-list --count HEAD` 的实际输出为准（含 1 次合并提交） |
| 追踪文件 | 204 个；Python 源码约 1.8 万行 |
| 远端链接 | https://github.com/linchar-p/tcm-rag-qa （公开仓库） |
| 远端分支 | `main`、`feature/triage-layer`（均已推送） |

远端建议：Gitee / GitHub / CNB 私有仓库；仓库名建议 `tcm-rag-qa`。

## 提交时间线（按日期，可在 `git log` 中逐条核对）

| 日期 | 提交 | 内容 | 对应工作 |
|---|---|---|---|
| 12-16 | `13ca8f1` | 初始化项目仓库，补齐基础材料 | README、requirements、需求分析/测试用例/部署说明、首份周报 |
| 12-16 | `781ad9b` | 分支提交：补充 Git 提交记录说明 | `feature/triage-layer` 分支上的个人提交演示 |
| 12-16 | `8e05c56` | 合并提交：合并分诊层文档分支到主干 | 分支 → 合并记录（见下方拓扑） |
| 12-16 | `b09df54` | 补充统计证据并清理仓库忽略规则 | 证据归档与大文件排除口径 |
| 12-16 | `d14a486` | 补齐答辩质询清单、证据自评与 LLaMA Factory 对照配置 | 答辩与工具链材料 |
| 12-16 | `d22a92e` | 记录 LLaMA Factory 安装验证与全量训练不可行的实测结论 | 工具链实测 |
| 12-16 | `c9be5b4` | 开题报告拟解决问题对齐三个具体实测问题并生成 v4 | 选题问题收敛 |
| 12-16 | `64f2363` | 修正 PPT P9 阶段成果数据口径并同步演讲稿 | 答辩材料口径统一 |
| 12-16 | `e21f4c3` | 归档 PPT 口径修正版与改前备份 | 版本留痕 |
| 12-17 | `2e8edee` | 按整改要求补指标公式方向、阶段方法台账与训一测一脚本 | 答辩后整改 |
| 12-17 | `7129d18` | 50 轮训一测一实验脚本（训练评测分离）与实测口径修正 | 实验框架 |
| 12-18 | `91f3258` | 补齐方向 1–3 诊断改进脚本与逐轮实验工具链 | 检索/数据/生成三方向改进实验 |
| 12-18 | `31e10dc` | 归档全量 358 题评测、显著性检验与方向 2–3 实验证据 | 实验结果与统计佐证 |
| 12-18 | `1c88a17` | 补齐 Git 提交说明、README 仓库信息与大文件忽略规则 | 考核佐证整理 |
| 12-18 | `37df377` | 移除已迁至桌面的旧版开题 PPT 归档 | 工作区清理（历史版本保留） |

## 分支/合并记录

```
* 37df377 chore: 移除已迁至桌面的旧版开题PPT归档 (main)
* 1c88a17 docs: 补齐Git提交说明、README仓库信息与大文件忽略规则
* 31e10dc docs: 归档全量358题评测、显著性检验与方向2-3实验证据
* 91f3258 feat: 补齐方向1-3诊断改进脚本与逐轮实验工具链
* 7129d18 feat: 50轮训一测一实验脚本(训练评测分离)与实测口径修正
* 2e8edee docs: 按老师整改要求补指标公式方向、阶段方法台账与训一测一脚本
* e21f4c3 docs: 归档PPT口径修正版与改前备份
* 64f2363 docs: 修正PPT P9阶段成果数据口径并同步演讲稿
* c9be5b4 docs: 开题报告拟解决问题对齐三个具体实测问题并生成v4
* d22a92e docs: 记录LLaMA Factory安装验证与全量训练不可行的实测结论
* d14a486 docs: 补齐答辩质询清单、证据自评与LLaMA Factory对照配置
* b09df54 chore: 补充统计证据并清理仓库忽略规则
*   8e05c56 merge: 合并分诊层文档分支到主干
|\
| * 781ad9b docs: 补充Git提交记录说明并演示分支提交 (feature/triage-layer)
|/
* 13ca8f1 docs: 补齐考核所需基础材料并初始化项目仓库
```

复现命令：**在哪敲命令**（Windows 终端，进入 `D:/tcm-ft` 后输入）

```bash
git log --graph --oneline --all        # 分支/合并拓扑
git log --format='%h %ad %an %s' --date=short   # 日期+作者+提交说明
git shortlog -sn --all                 # 每人提交数（个人贡献）
git show --stat 8e05c56                # 查看合并提交改了哪些文件
```

## 个人贡献说明

本项目为个人毕业设计，全部提交作者均为黄丹（`git shortlog -sn --all` 可核对，每人 1 项），
涵盖：需求与设计文档、检索与推理依据层、分诊层、训练与评测脚本、开题报告与答辩材料、
全部实验执行与证据归档。若为团队项目，另附《团队分工与个人贡献说明表》与互评表。

## 不入库内容与原因

- `models/`、各 `outputs/*merged/`、`outputs/exp50/adapters/`（适配器权重，合计数 GB）；
- `data/*.jsonl` 知识块与训练语料（约 170 MB）、`outputs/index/` 向量索引（约 102 MB）；
- `_speedtest3/`、各 `hf_trainer/` 临时目录、`logs/` 与 `*.log`（实验日志按目录例外保留关键日志）；
- 环境 `venv/`、缓存与临时文件。

以上通过 `README.md`、`docs/部署说明.md`、`.gitignore` 与 `docs/阶段方法与数据台账.md`
中的下载/生成步骤复现；`outputs/exp50/` 下的指标 json、显著性检验 json、逐题明细 jsonl、
实验记录 md 全部入库，保证结果可核对。

## 建远端与推送记录（已完成）

```
git remote add origin https://github.com/linchar-p/tcm-rag-qa.git
git push -u origin main
git push -u origin feature/triage-layer
```

验证：`git ls-remote --heads origin` 显示 `main`（410911b）与
`feature/triage-layer`（781ad9b）两条远端分支。
