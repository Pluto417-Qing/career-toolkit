"""内容精简器类型定义。"""

from typing import TypedDict


class CondensedEntry(TypedDict, total=False):
    """精简后的条目（与 resume-builder 的 YAML 源格式对齐）。"""
    id: str
    # 教育背景字段
    institution: str
    area: str
    degree: str
    gpa: str
    rank: str
    # 工作经历字段
    organization: str
    position: str
    department: str
    type: str  # 实习/全职
    summary: str
    # 项目经历字段
    name: str
    role: str
    url: str
    # 通用字段
    start: str
    end: str
    location: str
    courses: list[str]
    tech: list[str]
    highlights: list[str]


class CondensedResume(TypedDict, total=False):
    """精简后的简历。"""
    meta: dict
    basics: dict
    education: list[CondensedEntry]
    work: list[CondensedEntry]
    projects: list[CondensedEntry]
    skills: list[dict]
    word_count: int
    line_count: int
    estimated_pages: float
    fits_one_page: bool


class CondenseConfig(TypedDict, total=False):
    """精简配置。"""
    max_highlights_per_entry: int  # 每个条目最多保留亮点数
    max_work_entries: int  # 最多保留工作经历数
    max_project_entries: int  # 最多保留项目数
    page_char_limit: int  # 一页纸字符限制（约 600-800 字）
    page_line_limit: int  # 一页纸行数限制（约 30-35 行）
    remove_weak_verbs: bool  # 是否移除弱动词
    merge_dual_perspective: bool  # 是否合并双视角


DEFAULT_CONDENSE_CONFIG: CondenseConfig = {
    "max_highlights_per_entry": 3,
    "max_work_entries": 3,
    "max_project_entries": 3,
    "page_char_limit": 800,
    "page_line_limit": 35,
    "remove_weak_verbs": True,
    "merge_dual_perspective": True,
}