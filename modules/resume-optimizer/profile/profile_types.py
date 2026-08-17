"""信息库数据类型定义 (v3.0)。

v3.0 变更：
- 新增 MainCareer、PublicationEntry、GitHubRepoEntry
- 所有条目加 source / last_checked 字段
- 时间字段标准化：start_date/end_date + date_precision
"""

from typing import Any, Optional, TypedDict


class MetaInfo(TypedDict, total=False):
    """元信息。"""
    version: str
    created_at: str
    updated_at: str
    source: str  # interactive | upload | migrated
    last_sync_check: str  # 上次检查外部数据新鲜度的时间


class MainCareer(TypedDict, total=False):
    """个人主业。"""
    current_role: str
    current_org: str
    career_summary: str
    career_start: str  # YYYY-MM


class Basics(TypedDict, total=False):
    """基础信息。"""
    name: str
    label: str
    phone: str
    email: str
    profiles: list[dict]
    summary: str
    main_career: MainCareer
    descriptor: dict[str, Any]


class EducationEntry(TypedDict, total=False):
    """教育背景条目。"""
    id: str
    institution: str
    area: str
    degree: str
    gpa: str
    start: str               # 原始展示文本（兼容旧版）
    end: str
    start_date: str          # 标准化 YYYY-MM-DD
    end_date: str            # 标准化，null/空 = 至今
    date_precision: str     # day | month | year
    courses: list[str]
    honors: list[str]
    source: str              # manual | migrated
    last_checked: str
    descriptor: dict[str, Any]


class ProjectContext(TypedDict, total=False):
    """项目背景（项目做了什么）。"""
    name: str
    description: str
    business_value: str
    scale: str
    team_size: int
    tech_stack: list[str]


class PersonalContribution(TypedDict, total=False):
    """个人贡献（你做了什么）。"""
    id: str
    action: str
    target: str
    result: str
    impact: str
    tech_used: list[str]


class WorkEntry(TypedDict, total=False):
    """工作经历条目。"""
    id: str
    organization: str
    position: str
    department: str
    start: str
    end: str
    start_date: str          # 标准化
    end_date: str
    date_precision: str
    tech: list[str]
    project_context: ProjectContext
    personal_contribution: list[PersonalContribution]
    source: str
    last_checked: str
    descriptor: dict[str, Any]


class ProjectEntry(TypedDict, total=False):
    """项目经历条目。"""
    id: str
    name: str
    role: str
    tech: list[str]
    url: str
    start_date: str
    end_date: str
    date_precision: str
    project_context: ProjectContext
    personal_contribution: list[PersonalContribution]
    source: str
    last_checked: str
    descriptor: dict[str, Any]


class SkillEntry(TypedDict, total=False):
    """技能条目。"""
    id: str
    name: str
    keywords: list[str]
    descriptor: dict[str, Any]


class AwardEntry(TypedDict, total=False):
    """奖项条目。"""
    id: str
    title: str
    date: str
    awarder: str
    descriptor: dict[str, Any]


class PublicationEntry(TypedDict, total=False):
    """论文/发表条目。"""
    id: str
    title: str
    authors: list[dict]               # [{name, position, is_me}]
    author_position: int               # 第几作者
    venue: str                         # 期刊/会议名
    doi: str
    url: str
    publish_date: str                  # 标准化 YYYY-MM-DD
    date_precision: str
    abstract: str                      # 从 API 获取
    citations: int
    influential_citations: int
    s2_tldr: str                       # Semantic Scholar AI 摘要
    # PDF 解析三要素
    problem_summary: str               # ① 在解决什么问题
    results_summary: list[str]         # ② 有什么成果
    author_contributions_raw: str       # 原文 Author Contributions 段落
    pdf_available: bool
    pdf_parsed: bool
    # 用户手写
    user_contribution: str             # ③ 你做了什么
    # 来源跟踪
    source: str                         # manual | paper_import
    last_checked: str
    descriptor: dict[str, Any]


class GitHubRepoEntry(TypedDict, total=False):
    """GitHub 仓库条目。"""
    id: str
    repo_full_name: str                # owner/repo
    name: str
    url: str
    description: str                   # 从 API 取，用户可覆写
    stars: int
    forks: int
    language_primary: str
    language_breakdown: dict           # {TypeScript: 85, ...}
    topics: list[str]
    is_fork: bool
    created_at: str                    # 仓库创建时间
    last_push: str                      # 最后 push
    # 贡献分析（事实指标）
    contribution_analysis: dict        # {role, total_commits, contribution_ratio, key_modules, ...}
    # 用户手写的贡献描述
    extracted_contributions: list[str]
    # 来源跟踪
    source: str                         # manual | github_import
    last_checked: str
    descriptor: dict[str, Any]


class Profile(TypedDict, total=False):
    """用户信息库 (v3.0)。"""
    meta: MetaInfo
    basics: Basics
    education: list[EducationEntry]
    work: list[WorkEntry]
    projects: list[ProjectEntry]
    skills: list[SkillEntry]
    awards: list[AwardEntry]
    publications: list[PublicationEntry]        # 新增
    github_repos: list[GitHubRepoEntry]          # 新增


class SelectionResult(TypedDict, total=False):
    """筛选结果。"""
    education: list[dict]  # {id, score, reason}
    work: list[dict]
    projects: list[dict]
    github_repos: list[dict]    # 新增
    publications: list[dict]    # 新增
    hidden_entries: list[dict]  # 被隐藏的条目


class PageConstraint(TypedDict, total=False):
    """一页纸约束。"""
    max_pages: int
    paper_size: str
    font_size_min: int
    max_education_entries: int
    max_work_entries: int
    max_project_entries: int
    max_highlights_per_work: int
    max_highlights_per_project: int


class CondensedResume(TypedDict, total=False):
    """精简后的简历。"""
    meta: dict
    basics: Basics
    education: list[dict]
    work: list[dict]
    projects: list[dict]
    skills: list[dict]
    word_count: int
    estimated_pages: float
