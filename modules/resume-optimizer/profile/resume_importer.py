"""简历导入器：从已有简历 YAML 提取硬性信息到信息库。

原则：
- 只摘取硬性信息（姓名、日期、机构名、技术栈等）
- 删去描述性/特异性表达（自我评价、形容词、主观描述）
- 标记 need_supplement = True，由后续交互追问补充
"""

import time
import uuid
from typing import Optional

import yaml


# basics 中保留的硬性字段
BASICS_HARD_FIELDS = {
    "name", "english_name", "label", "phone", "email", "location",
    "gender", "birth", "avatar", "profiles",
}

# education 中保留的硬性字段
EDUCATION_HARD_FIELDS = {
    "institution", "area", "degree", "gpa", "rank",
    "start", "end", "start_date", "end_date", "date_precision",
    "location", "courses",
}

# work 中保留的硬性字段
WORK_HARD_FIELDS = {
    "organization", "position", "department", "type",
    "start", "end", "start_date", "end_date", "date_precision",
    "location", "tech",
}

# projects 中保留的硬性字段
PROJECT_HARD_FIELDS = {
    "name", "role", "start", "end", "start_date", "end_date",
    "date_precision", "url", "tech",
}

# awards 中保留的硬性字段
AWARD_HARD_FIELDS = {
    "title", "date", "awarder",
}

# skills 中保留的硬性字段
SKILL_HARD_FIELDS = {
    "name", "level", "keywords",
}


class ResumeImporter:
    """从已有简历导入到信息库。"""

    def import_resume(self, resume_path: str) -> dict:
        """从简历 YAML 导入信息库。

        参数：
            resume_path: 简历 YAML 文件路径

        返回：
            导入结果：{
                "profile": 信息库 dict,
                "extracted": 提取的硬性信息统计,
                "stripped": 删去的描述性内容统计,
                "missing": 缺失字段列表（需交互追问）
            }
        """
        with open(resume_path, "r", encoding="utf-8") as f:
            old_resume = yaml.safe_load(f) or {}

        profile = {}
        extracted = {}
        stripped = {}
        missing = []

        # 元信息
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        profile["meta"] = {
            "version": "3.0",
            "created_at": now,
            "updated_at": now,
            "source": "resume_import",
            "migrated_from": resume_path,
        }

        # 基础信息：只保留硬性字段
        profile["basics"], ext_basic, str_basic = self._import_basics(
            old_resume.get("basics", {})
        )
        extracted["basics"] = ext_basic
        stripped["basics"] = str_basic

        # 教育背景
        profile["education"] = []
        for edu in old_resume.get("education", []):
            entry, missing_fields = self._import_education(edu)
            profile["education"].append(entry)
            if missing_fields:
                missing.append({
                    "section": "education",
                    "id": entry.get("id", ""),
                    "name": entry.get("institution", ""),
                    "missing": missing_fields,
                })

        # 工作经历
        profile["work"] = []
        for work in old_resume.get("work", []):
            entry, missing_fields = self._import_work(work)
            profile["work"].append(entry)
            if missing_fields:
                missing.append({
                    "section": "work",
                    "id": entry.get("id", ""),
                    "name": entry.get("organization", ""),
                    "missing": missing_fields,
                })

        # 项目经历
        profile["projects"] = []
        for proj in old_resume.get("projects", []):
            entry, missing_fields = self._import_project(proj)
            profile["projects"].append(entry)
            if missing_fields:
                missing.append({
                    "section": "projects",
                    "id": entry.get("id", ""),
                    "name": entry.get("name", ""),
                    "missing": missing_fields,
                })

        # 技能
        profile["skills"] = []
        for skill in old_resume.get("skills", []):
            entry = {k: v for k, v in skill.items()
                     if k in SKILL_HARD_FIELDS and v}
            profile["skills"].append(entry)

        # 奖项
        profile["awards"] = []
        for award in old_resume.get("awards", []):
            entry = {k: v for k, v in award.items()
                     if k in AWARD_HARD_FIELDS and v}
            if entry.get("title"):
                entry["id"] = f"award_{uuid.uuid4().hex[:6]}"
                entry["source"] = "resume_import"
                profile["awards"].append(entry)

        extracted["education_count"] = len(profile["education"])
        extracted["work_count"] = len(profile["work"])
        extracted["project_count"] = len(profile["projects"])
        extracted["skill_count"] = len(profile["skills"])
        extracted["award_count"] = len(profile["awards"])
        stripped["highlights_removed"] = sum(
            len(w.get("highlights", [])) for w in old_resume.get("work", [])
        ) + sum(
            len(p.get("highlights", [])) for p in old_resume.get("projects", [])
        )

        return {
            "profile": profile,
            "extracted": extracted,
            "stripped": stripped,
            "missing": missing,
        }

    def _import_basics(self, old_basics: dict) -> tuple[dict, dict, dict]:
        """导入基础信息，只保留硬性字段。

        返回：(清理后的 basics, 提取的字段, 删去的字段)
        """
        cleaned = {}
        extracted = {}
        stripped = {}

        for key, value in old_basics.items():
            if key in BASICS_HARD_FIELDS and value:
                cleaned[key] = value
                extracted[key] = True
            else:
                stripped[key] = type(value).__name__

        # descriptor 初始化
        cleaned["descriptor"] = {}

        return cleaned, extracted, stripped

    def _import_education(self, edu: dict) -> tuple[dict, list]:
        """导入教育背景，只保留硬性字段。

        返回：(清理后的 entry, 缺失字段列表)
        """
        cleaned = {
            "id": f"edu_{uuid.uuid4().hex[:6]}",
            "source": "resume_import",
            "descriptor": {
                "migrated_from": "resume_v1",
                "user_importance_rating": 5,
            },
        }

        for key, value in edu.items():
            if key in EDUCATION_HARD_FIELDS and value:
                cleaned[key] = value

        # 检测缺失字段
        missing = []
        if not cleaned.get("institution"):
            missing.append("institution")
        if not cleaned.get("start") and not cleaned.get("start_date"):
            missing.append("start_date")

        # 标记需要补充
        if missing:
            cleaned["descriptor"]["need_supplement"] = True
            cleaned["descriptor"]["missing_fields"] = missing

        return cleaned, missing

    def _import_work(self, work: dict) -> tuple[dict, list]:
        """导入工作经历，只保留硬性字段。

        highlights（描述性内容）被删去，标记需要补充 personal_contribution。
        """
        cleaned = {
            "id": f"work_{uuid.uuid4().hex[:6]}",
            "source": "resume_import",
            "descriptor": {
                "migrated_from": "resume_v1",
                "user_importance_rating": 5,
                "need_supplement": True,
            },
        }

        for key, value in work.items():
            if key in WORK_HARD_FIELDS and value:
                cleaned[key] = value

        # 初始化空的双视角结构（待交互补充）
        cleaned["project_context"] = {
            "name": cleaned.get("department", ""),
            "description": "",
            "scale": "",
        }
        cleaned["personal_contribution"] = []

        # 检测缺失字段
        missing = []
        if not cleaned.get("organization"):
            missing.append("organization")
        if not cleaned.get("start") and not cleaned.get("start_date"):
            missing.append("start_date")
        if not cleaned.get("personal_contribution"):
            missing.append("personal_contribution（你做了什么）")
        if not cleaned.get("project_context", {}).get("description"):
            missing.append("project_context（项目做了什么）")

        if missing:
            cleaned["descriptor"]["missing_fields"] = missing

        return cleaned, missing

    def _import_project(self, proj: dict) -> tuple[dict, list]:
        """导入项目经历，只保留硬性字段。

        highlights（描述性内容）被删去，标记需要补充 personal_contribution。
        """
        cleaned = {
            "id": f"proj_{uuid.uuid4().hex[:6]}",
            "source": "resume_import",
            "descriptor": {
                "migrated_from": "resume_v1",
                "user_importance_rating": 5,
                "need_supplement": True,
            },
        }

        for key, value in proj.items():
            if key in PROJECT_HARD_FIELDS and value:
                cleaned[key] = value

        # 初始化空的双视角结构（待交互补充）
        cleaned["project_context"] = {
            "name": cleaned.get("name", ""),
            "description": "",
            "scale": "",
        }
        cleaned["personal_contribution"] = []

        # 检测缺失字段
        missing = []
        if not cleaned.get("name"):
            missing.append("name")
        if not cleaned.get("start") and not cleaned.get("start_date"):
            missing.append("start_date")
        if not cleaned.get("personal_contribution"):
            missing.append("personal_contribution（你做了什么）")
        if not cleaned.get("project_context", {}).get("description"):
            missing.append("project_context（项目做了什么）")

        if missing:
            cleaned["descriptor"]["missing_fields"] = missing

        return cleaned, missing
