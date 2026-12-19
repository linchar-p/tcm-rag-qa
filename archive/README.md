# archive 归档目录说明

归档日期：2026-12-18。本目录存放**不再参与当前运行与最终评测口径**的历史产物，按原工程目录结构分类保存；**不纳入 Git**（见 `.gitignore`）。

**2026-12-19 更新**：`outputs/weights/`（历史模型权重，20.4 GB）已删除以释放 D 盘空间——纯权重可用 `scripts/train_*.py` + 保留的训练语料重建，且不影响报告数字。`outputs/weights/` 以外的内容（早期实验数据、旧语料、旧脚本、旧文档）**全部保留**，当前 `archive/` 约 347 MB。

当前工程运行（`scripts/web_demo.py`）与最终口径（`outputs/exp50/`、`docs/需求分析.md`）所需文件均在 `outputs/`、`data/` 原位保留，**未移入本目录**。

## 目录结构

| 路径 | 内容 | 大小 |
|---|---|---:|
| ~~`outputs/weights/`~~ | ~~历史模型权重与适配器~~ **已于 2026-12-19 删除** | — |
| `outputs/experiments/` | 历史实验目录（非最终口径，含一手 results.json / 逐题 gen / sig 检验 / 图） | 156 MB |
| `outputs/files/` | 散落在 outputs 顶层的旧日志/旧图/旧对比文件 | 528 KB |
| `data/` | 历史数据版本（旧训练语料、旧检索上下文） | 189 MB |
| `scripts/` | 一次性脚本（PPT 修订、开题稿修改、旧报告生成） | 504 KB |
| `logs/` | 环境安装日志（2026-10-12） | 100 KB |
| `docs/` | 旧版开题报告（19 篇基线版，已被 v4 取代） | 1.1 MB |
| `trash/` | 确认无用的文件（tt.json、空的 web_demo 日志），可随时删 | 4 KB |

## outputs/weights/ 明细（已删除，仅留档说明曾归档内容）

| 目录 | 说明 |
|---|---|
| `retrain_r1/` | 早期 R1 重训（adapter、merged、bench），已被 R2 取代 |
| `retrain_r2_merged/` | R2 合并权重（**web_demo 实际加载的是 `outputs/retrain_r2/adapter`，未动**） |
| `qwen25-tcm-lora-merged/` | 首次全量 28,194 条 QLoRA 3 epoch 的合并权重（答辩旧 loss 2.549→0.302 那一版） |
| `r3fast-merged/` | R3-fast 合并权重 |
| `termalign-merged/`、`termalign/` | 术语对齐实验（结论：术语引导有害） |
| `qwen15-tcm-lora/` | 最早 QLoRA 适配器 + checkpoint-26/39 |
| `retrain_r3/`、`retrain_r3fast/` | R3 / R3-fast 重训产物；最终实验只用其语料 `data/train_rag_r3_fast.jsonl` |
| `lf_smoke/`、`lf_smoke320/` | LLaMA Factory 冒烟测试输出 |
| `exp50_adapters/` | exp50 逐轮适配器 ep001–ep010（**ep003 除外**：最终采用的 ep3 适配器保留在 `outputs/exp50/adapters/ep003`） |
| `exp50_clean_adapters/` | 方向 2 清洗重训的 5 轮适配器 |
| `exp50_hf_trainer/`、`exp50_clean_hf_trainer/` | Trainer 训练状态/checkpoint（exp50 的指标与逐题明细仍在原位） |

## outputs/experiments/ 明细

`exp_survey/`（前期综述对比实验）、`exp_ab_week/`（AB 周报实验）、`matrix/`、`retrieval_opt/`（检索优化）、`eval/`、`baseline_raw/`、`corpus_clean/`（语料清洗版及索引）、`termguide/`（术语引导，结论为负面）、`pdf_read/`、`ppt_papers/`、`ppt_preview/`（PPT 预览截图）、`p9_check/`、`本轮成果汇报_2026-11-30/`、`exp50_smoke/`、`exp50_smoke2/`（冒烟测试）、`_speedtest*/`（测速临时产物）。

## data/ 明细

旧训练语料版本：`train_rag_r1.jsonl`、`train_rag_r2.jsonl`、`train_rag_r2_large.jsonl`、`train_rag_r2b_2000/2400/3000.jsonl`、`train_rag_r3.jsonl`、`train_rag_smoke.jsonl`；旧检索上下文：`rag_contexts.jsonl`、`_cf/_neg/_noise/_clean`、`rag_contexts_v2_top7/top10/termfill.jsonl`；其他：`kb_chunks_clean.jsonl`、`_cache_user_docs.jsonl`、`train.jsonl`、`test.jsonl`、`train_bench.jsonl`。

> 注意：`docs/阶段方法与数据台账.md` 等文档引用的 `data/train_rag_r2b.jsonl`、`data/train_rag_termalign.jsonl`、`data/train_rag_r1_small.jsonl`、`data/train_rag_r2b_final.jsonl` 仍保留在 `data/` 原位，未归档。

## scripts/ 明细（43 个一次性脚本）

PPT 制作与修订（`make_ppt.py`、`build_ppt*.py`、`fix_ppt_*.py`、`revise_ppt_p9.py`、`patch_ppt_layout.py`、`reorder_and_connect_ppt.py`、`finalize_p11.py` 等）、开题报告修改（`revise_kaiti_*.py`、`build_retrain_docx.py`）、HTML/讲稿/汇报材料生成（`build_speech_html.py`、`make_speech_5min.py`、`build_systemdesign_html.py`、`build_impltest_html.py`、`make_papers_html.py`、`make_papers_ppt.py`、`build_compare_html.py`、`build_comparison.py`、`make_report.py`、`make_self_assessment.py`、`make_weekly_ab_report.py`）及诊断杂项（`_diag.py`、`test_compare.py`、`read_cnki_cookies.py`）。

## 如何恢复 / 删除

- **恢复实验数据**：把对应子目录移回原路径即可（如 `archive/outputs/experiments/exp_ab_week/` → `outputs/exp_ab_week/`）。
- **权重已删**：早期模型权重无法从本目录恢复；如需重建，用保留的 `data/train_rag_*.jsonl` 语料 + `scripts/train_*.py` 重新训练。基座模型仍在 `models/Qwen2.5-1.5B-Instruct`，最终适配器 `outputs/exp50/adapters/ep003` 未动。
- **删除**：`outputs/weights/` 已删；剩余 347 MB 为早期实验一手数据，建议保留。若确认不需要，可整体删除 `archive/`，不影响 `web_demo.py` 与 `exp50` 证据复算。
