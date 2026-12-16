# Git 提交记录说明

用于《科创任务考核-学生.xlsx》"代码仓库与团队协作（10 分）"佐证。

## 仓库信息

- 本地路径：`D:/tcm-ft`
- 分支：`main`（主干）、`feature/triage-layer`（分诊层与文档补齐）
- 提交者：黄丹
- 远端：待建（建好后把 HTTPS 链接填到下方）

远端链接：__________（尚未创建；建议 Gitee / GitHub / CNB 私有仓库）

## 记录口径

1. 首次提交 `13ca8f1 docs: 补齐考核所需基础材料并初始化项目仓库`：
   - 新增 `.gitignore`、`README.md`、`requirements.txt`；
   - 新增 `docs/需求分析.md`、`docs/测试用例.md`、`docs/部署说明.md`；
   - 新增 `reports/周报/2026-12-16.md`；
   - 纳入 `scripts/` 现有脚本与可追溯证据文件（模型权重、索引、大体量语料不入库）。
2. 分支提交：在 `feature/triage-layer` 上补充本说明，演示"分支 → 合并"流程。
3. 合并提交：将 `feature/triage-layer` 合并回 `main`，保留分支/合并记录。

## 不入库内容

- `models/`、`outputs/` 下的模型权重与合并权重（约 5.5 GB + 多个 2.9 GB 目录）；
- `data/*.jsonl` 知识块与训练语料（约 170 MB）；
- `outputs/index/` 向量索引（约 102 MB）、`outputs/history/` SQLite 历史库；
- `venv/`、缓存、日志。

这些内容通过 `README.md` 和 `docs/部署说明.md` 中的下载/生成步骤复现，不在 Git 中堆放大文件。
