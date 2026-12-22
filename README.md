# 基于 RAG 的中医药知识智能问答系统

本科毕业设计项目。目标：把中医药知识问答从"能答"推进到"可核对"——答案逐句标出原文依据，急症先分级，配伍禁忌优先提示原文出处。

> 系统仅用于学习研究与知识辅助，不作为医疗诊断依据；急症请按页面提示立即就医或拨打 120。

## 1. 当前实现

- **基座**：Qwen2.5-1.5B-Instruct（约 15.4 亿参数，28 层，隐藏维 1536，bf16，上下文 32768）。
- **微调**：QLoRA / 4bit NF4，r=16，α=32， dropout=0.05，学习率 2e-4；网页生成器为论文终版 `outputs/exp50/adapters/ep003`（全量 358 题评测的最优轮次），与论文数据口径一致。
- **检索**：bge-base-zh-v1.5 top10 + bge-reranker-v2-m3 精排 top5 + BM25/向量 RRF（α=0.5）+ reverse 重打包。
- **推理依据层**：句级二元组覆盖度溯源（阈值 0.30）、证候鉴别并列候选、反畏药对前置扫描、14 条红旗征分诊规则。
- **交互**：Gradio 三标签页面（问答 / 历史记录 / 系统说明），SQLite 持久化历史，本地运行不依赖云端 API。

## 2. 数据口径

| 项目 | 数量 | 位置 |
|---|---:|---|
| 原始资料 | 766 份 / 2.61 GB | `中医药资料/`（工程内，不入库） |
| 知识块 | 68,868 | `data/kb_chunks.jsonl` |
| 指令训练语料 | 28,194 | `data/train_v2.jsonl` |
| 领域术语 | 9,494 | `data/lexicon.json` |
| 生成式评测 | 358 条有效行 | `data/eval_gen.jsonl` |
| 选择题评测 | 800 | `data/eval_mcq.jsonl` |
| 证型条目 | 283（263 带舌脉） | `data/syndrome_kb.json` |
| 反畏规则 | 12 组 / 289 药对 | `data/contra_rules.json` |
| 分诊规则 | 14 条 | `data/triage_rules.json` |

说明：`data/data_stats.json` 中 `eval_gen=360` 是早期统计；当前 `data/eval_gen.jsonl` 实际有效行为 358，评测脚本按 358 题计算。评测集不进训练、不进检索索引；派生训练数据与评测集无交集。

## 3. 目录

```
scripts/                训练、检索、评测、网页、证据生成脚本（一次性 PPT/开题脚本已归档）
data/                   规则表、词表、评测集、知识块（jsonl 大文件不入库）
models/                 基座与检索模型权重（不入库）
outputs/exp50/          逐轮训练与 358 题全量评测证据（指标、逐题明细、显著性检验；ep003 适配器保留）
outputs/exp50_clean/    方向 2 清洗语料重训的 120 题对照证据
outputs/index/          向量索引（不入库）
outputs/exp50/          网页加载 ep003 适配器；R2 为其前身（历史对照，不入库）
outputs/reason_layer/   推理依据层与分诊层证据 json 与说明（入库）
outputs/REPORT_PACKAGE/ 实验总表与汇报摘要（入库）
outputs/eval_v2/        评测结果汇总（仅 results.json 入库）
outputs/figs/           需求文档三张示意图（不入库，可由脚本重绘）
docs/                   需求分析、测试用例、部署说明、Git 提交说明、指标口径、阶段台账等
docs/交付文档/          各考核项 Word/PDF 交付件（开题报告、需求分析、系统设计、源代码与运行说明、测试用例与测试报告、部署文档、用户手册、科创实战项目手册）
docs/templates/         《科创实战项目手册》空白模板（由学院 .doc 模板转换，供 build_project_manual.py 填写）
docs/自评/              考核自评与证据清单
reports/周报/            每周进展记录（按阶段汇报 PPT 1–7 顺序补齐第 1–7 周周报，另含 2026-12-16 周报；Word 交付件见 docs/交付文档/学生周报/）
参考文献/                19 篇核心参考文献 PDF
中医药资料/              原始资料 766 份（不入库）
archive/                历史归档（旧权重、旧数据版本、旧实验、一次性脚本），不入库，见 archive/README.md
requirements.txt        当前环境依赖快照
Dockerfile / docker-compose.yml / .dockerignore / requirements-docker.txt
                        Docker GPU 单机部署文件（开发机未安装 Docker，未做镜像构建验证）
deploy/                 一键启动脚本（start_web.bat / start_web.sh）与部署包清单
scripts/check_deploy.py 部署环境自检（24 项，支持 --json 落盘）
outputs/部署验证_2026-12-22/  部署实测证据（环境自检、首页截图、演示实测、启动日志）
```

归档说明：2026-12-18 把不再参与运行与评测的历史产物移入 `archive/`（21 GB），目录结构与原工程一致（`archive/outputs/weights/`、`experiments/`、`data/`、`scripts/`）。当前运行（`web_demo.py`）与最终口径（`exp50` + `docs/需求分析.md`）所需文件均保留在 `outputs/` 与 `data/` 原位，未受影响。

## 4. 环境与启动

依赖快照来自 Python 3.12.7 + CUDA 12.4 的 Windows 环境；关键版本：torch 2.6.0+cu124、transformers 5.19.0、peft 0.21.2、bitsandbytes 0.50.2、gradio 6.30.0。

**在哪敲命令**（Windows 终端，工程根目录 `D:/tcm-ft`）：

```bash
# 1. 建环境并装依赖（首次）
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. 准备模型权重（首次；下载脚本只负责 bge 两个模型）
venv\Scripts\python.exe scripts\download_models.py
# Qwen2.5-1.5B-Instruct 需自行下载到 models/Qwen2.5-1.5B-Instruct

# 3. 构建向量索引（首次，或知识块更新后）
venv\Scripts\python.exe scripts\build_dense_index.py

# 4. 启动网页问答
venv\Scripts\python.exe scripts\web_demo.py
```

浏览器打开终端打印的地址，默认 `http://127.0.0.1:7860`。首次加载模型约 1–2 分钟，显存占用约 4.5 GB。

评测与训练命令见 `docs/部署说明.md`。不要在没有 GPU 的环境下直接跑训练或全量评测。

## 5. 证据与结果

- 2×2 对照矩阵、显著性检验、检索天花板：`outputs/REPORT_PACKAGE/实验总表.md`
- 溯源 61.5%（358 题 / 707 句断言 / 435 句有支撑）：`outputs/reason_layer/证据_推理依据层_2026-12-13.json`
- 急症分级改前 6/10 提"立即"、仅 1 条置顶、1 条提 120：`outputs/reason_layer/证据_紧急度分级_2026-12-14.json`
- 知识库分诊缺口（"立即就医"0 次、可执行转诊表述 7 块）：`outputs/reason_layer/证据_分诊知识缺口_2026-12-14.json`
- 分诊层改后急症 10/10 判 L1、轻症 0 误报：`outputs/reason_layer/证据_分诊层对照_2026-12-14.json`
- 甘草甘遂检索与答案依据核对：`outputs/reason_layer/证据_甘草甘遂检索_2026-12-13.json`
- 开题报告数字核对表：`outputs/开题报告_数据核对表_2026-12-13.md`（本地工作副本）

结论口径：配对 bootstrap 95%CI 含 0 判为不显著；未宣称 R3-fast 有显著收益，也未宣称术语引导有效（实测有害）。

## 6. 仓库与提交记录

- 本地仓库：`D:/tcm-ft`；远端仓库：https://github.com/linchar-p/tcm-rag-qa （公开）。
- 提交记录含 1 次分支合并，提交者均为本人；分支 `main` / `feature/triage-layer`；总数以 `git rev-list --count HEAD` 为准。
- 提交时间线、分支/合并拓扑、逐条内容、个人贡献与不入库说明见 `docs/Git提交说明.md`。
- 复试现命令：`git log --graph --oneline --all`、`git shortlog -sn --all`。

## 7. 边界与待办

- 1.5B 基座 + 8GB 显存存在能力上限；生成答案长度与幻觉密度仍受检索天花板约束。
- 溯源是句级二元组覆盖度代理指标，不是人工逐句标注；阈值 0.20/0.30/0.40 分别对应 72.98%/61.5%/53.32%。
- 急症/轻症各 10 条为自建小样本，仅作现状描述，不作统计推断。
- 待补：项目报告、答辩 PPT、3–5 分钟演示视频（组内互评表如学院要求）；用户手册与《科创实战项目手册》已交付（docs/交付文档/）。
