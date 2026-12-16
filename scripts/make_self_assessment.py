# -*- coding: utf-8 -*-
"""Generate bounded self-assessment JSONs from the scholar-evaluation templates.

The output is a local developmental self-review of the scholarly work, not a
score for a person, a ranking, or any award/admission decision.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TPL = Path(
    "C:/Users/24706/WorkBuddy/2026-11-10-15-10-46/_work/teacher_task/"
    "scholar-evaluation/assets"
)
OUT = ROOT / "docs" / "自评"
OUT.mkdir(parents=True, exist_ok=True)

RUBRIC_ID = "RUBRIC-TCM-RAG-2026"
EVAL_ID = "EVAL-TCM-RAG-2026-12-16"
WORK_ID = "WORK-TCM-RAG-2026-12-16"


def load(name):
    return json.loads((TPL / name).read_text(encoding="utf-8"))


def dump(name, obj):
    path = OUT / name
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("wrote", path.relative_to(ROOT))


def local_ref(rel):
    """A local locator reference (no http/file scheme, no newline)."""
    return "LOCAL:" + rel.replace("\\", "/")


# ---------- rubric ----------
rubric = load("rubric_template.json")
rubric["rubric_id"] = RUBRIC_ID
rubric["title"] = "中医药RAG问答系统开发性自评量规（非评分、非排名）"
rubric["construct"]["definition"] += (
    " 本项目将五个标准维度映射到科创考核表的五个方面：问题界定→需求设计，"
    "文献基础→创新实用，方法设计→功能代码，分析结论→测试部署，"
    "透明性→过程记录与文档材料。映射仅用于自查证据覆盖，"
    "不是对考核表百分制分数的换算。"
)
rubric["construct"]["boundaries"].append(
    "本量规只评价项目工作及其证据，不评价学生本人，也不用于同学排名或评奖。"
)
rubric["provenance"]["owner_role"] = "学生本人（开发性自评）"
rubric["provenance"]["last_reviewed_date"] = "2026-12-16"
labels = {
    "question_scope": "问题界定与范围（对应需求设计）",
    "literature_contribution": "文献基础与贡献界定（对应创新实用）",
    "method_design": "方法与设计适配（对应功能代码）",
    "analysis_claims": "分析与结论边界（对应测试部署）",
    "transparency_integrity": "透明性与可追溯（对应过程记录与文档）",
}
for criterion in rubric["criteria"]:
    criterion["label"] = labels[criterion["criterion_id"]]
dump("rubric_项目自评.json", rubric)

# ---------- evaluation ----------
evaluation = load("evaluation_template.json")
evaluation["evaluation_id"] = EVAL_ID
evaluation["rubric_id"] = RUBRIC_ID
evaluation["work_id"] = WORK_ID
evaluation["data_classification"] = "deidentified_low_stakes"
ratings = [
    ("question_scope", 3, 1, ["E01", "E02", "E03"]),
    ("literature_contribution", 2, 2, ["E04", "E05"]),
    ("method_design", 3, 1, ["E06", "E07", "E08"]),
    ("analysis_claims", 2, 2, ["E09", "E10", "E11", "E12"]),
    ("transparency_integrity", 3, 1, ["E13", "E14", "E15"]),
]
evaluation["ratings"] = [
    {
        "criterion_id": cid,
        "status": "rated",
        "score": score,
        "uncertainty": unc,
        "evidence_ids": ids,
        "rationale_ref": local_ref("docs/自评/自评说明.md#" + cid),
    }
    for cid, score, unc, ids in ratings
]
dump("evaluation_自评.json", evaluation)

# ---------- evidence manifest ----------
files = {
    "E01": ("question_scope", "section", "docs/需求分析.md", "需求与验收标准"),
    "E02": ("question_scope", "section", "outputs/开题报告_数据核对表_2026-12-13.md", "三问题数字口径"),
    "E03": ("question_scope", "section", "outputs/开题报告_选题背景重写_2026-12-14_v3.docx", "选题背景四段"),
    "E04": ("literature_contribution", "section", "outputs/开题报告_选题背景重写_2026-12-14_v3.docx", "19篇文献沿用"),
    "E05": ("literature_contribution", "section", "outputs/开题报告_数据核对表_2026-12-13.md", "数字与文献出处核对"),
    "E06": ("method_design", "code", "scripts/train_qlora.py", "4bit NF4 r=16 训练实现"),
    "E07": ("method_design", "section", "README.md", "数据规模与训练/评测隔离"),
    "E08": ("method_design", "protocol", "docs/测试用例.md", "20条分诊用例与缺陷记录"),
    "E09": ("analysis_claims", "dataset", "outputs/eval_v2/results.json", "2x2对照结果"),
    "E10": ("analysis_claims", "dataset", "outputs/reason_layer/证据_推理依据层_2026-12-13.json", "61.5%代理指标"),
    "E11": ("analysis_claims", "dataset", "outputs/reason_layer/证据_分诊层对照_2026-12-14.json", "分诊前后对照"),
    "E12": ("analysis_claims", "table", "outputs/REPORT_PACKAGE/实验总表.md", "实验汇总与显著性"),
    "E13": ("transparency_integrity", "section", "docs/Git提交说明.md", "提交与分支记录说明"),
    "E14": ("transparency_integrity", "dataset", "outputs/reason_layer/证据_分诊层对照_2026-12-14.json", "逐题证据可核对"),
    "E15": ("transparency_integrity", "section", "docs/部署说明.md", "运行与部署步骤"),
}
manifest = {
    "schema_version": "2.0",
    "evaluation_id": EVAL_ID,
    "work_id": WORK_ID,
    "data_classification": "deidentified_low_stakes",
    "evidence": [],
}
for eid, (cid, source_type, rel, claim) in files.items():
    path = ROOT / rel
    if not path.exists():
        raise SystemExit("证据文件不存在: " + rel)
    manifest["evidence"].append(
        {
            "evidence_id": eid,
            "criterion_ids": [cid],
            "source_type": source_type,
            "locator_ref": local_ref(rel),
            "claim_ref": local_ref("docs/自评/自评说明.md#" + eid + "-" + claim),
            "access_status": "available",
            "verification_status": "verified",
        }
    )
dump("evidence_manifest.json", manifest)
