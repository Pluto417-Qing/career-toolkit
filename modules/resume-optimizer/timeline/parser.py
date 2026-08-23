"""时间轴解析器。

从 Profile 提取所有条目，标准化为 TimelineEvent 列表。
"""

import re
from datetime import datetime
from typing import Any, Optional


class TimelineEvent:
    """时间轴事件。"""

    def __init__(self, entry_type: str, name: str,
                 start: str, end: str = "",
                 precision: str = "month",
                 metadata: dict = None):
        self.entry_type = entry_type     # education | work | project | github_repo | publication | award
        self.name = name
        self.start = start               # ISO 格式 YYYY-MM-DD
        self.end = end                   # 空 = 至今
        self.precision = precision       # day | month | year
        self.metadata = metadata or {}

    @property
    def is_ongoing(self) -> bool:
        return not self.end

    @property
    def sort_key(self) -> str:
        return self.start or "0000-01-01"

    def to_dict(self) -> dict:
        return {
            "entry_type": self.entry_type,
            "name": self.name,
            "start": self.start,
            "end": self.end,
            "precision": self.precision,
            "is_ongoing": self.is_ongoing,
            "metadata": self.metadata,
        }


def parse_date(raw: str) -> tuple[str, str]:
    """将各种日期格式解析为标准化 YYYY-MM-DD。

    支持格式：
    - "2021.07" → "2021-07-01", "month"
    - "2021-07" → "2021-07-01", "month"
    - "2021年7月" → "2021-07-01", "month"
    - "2021" → "2021-01-01", "year"
    - "2021-07-15" → "2021-07-15", "day"

    返回：
        (标准化日期, 精度)
    """
    if not raw:
        return "", "year"

    raw = raw.strip()

    # 至今 / current
    if raw.lower() in ("至今", "now", "current", "present"):
        return "", "month"

    # YYYY-MM-DD
    match = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw)
    if match:
        y, m, d = match.groups()
        return f"{y}-{int(m):02d}-{int(d):02d}", "day"

    # YYYY-MM 或 YYYY.MM
    match = re.match(r"(\d{4})[.\-](\d{1,2})", raw)
    if match:
        y, m = match.groups()
        return f"{y}-{int(m):02d}-01", "month"

    # YYYY年MM月
    match = re.match(r"(\d{4})年(\d{1,2})月", raw)
    if match:
        y, m = match.groups()
        return f"{y}-{int(m):02d}-01", "month"

    # YYYY年
    match = re.match(r"(\d{4})年", raw)
    if match:
        return f"{match.group(1)}-01-01", "year"

    # YYYY
    match = re.match(r"(\d{4})", raw)
    if match:
        return f"{match.group(1)}-01-01", "year"

    return "", "year"


def parse_period(period: str) -> tuple[str, str, str]:
    """解析时间段字符串。

    支持格式：
    - "2021.07 - 2023.06"
    - "2021.07 - 至今"
    - "2021-07 to 2023-06"

    返回：
        (start_date, end_date, precision)
    """
    if not period:
        return "", "", "year"

    # 分割符
    parts = re.split(r"\s*(?:-|to|~|—|–)\s*", period, maxsplit=1)

    if len(parts) == 1:
        # 单个日期，当作 start
        start, prec = parse_date(parts[0])
        return start, "", prec

    start_raw = parts[0].strip()
    end_raw = parts[1].strip()

    start, start_prec = parse_date(start_raw)
    end, end_prec = parse_date(end_raw)

    # 取较粗的精度
    precision = "day"
    for p in [start_prec, end_prec]:
        if p == "year":
            precision = "year"
        elif p == "month" and precision == "day":
            precision = "month"

    return start, end, precision


def extract_timeline_events(profile: dict) -> list[TimelineEvent]:
    """从 Profile 提取所有时间轴事件。

    参数：
        profile: 用户信息库

    返回：
        按时间排序的 TimelineEvent 列表
    """
    events = []

    # 教育背景
    for edu in profile.get("education", []):
        start_raw = edu.get("start_date") or edu.get("start", "")
        end_raw = edu.get("end_date") or edu.get("end", "")
        start, s_prec = parse_date(start_raw) if start_raw else ("", "year")
        end, e_prec = parse_date(end_raw) if end_raw else ("", "year")

        # 如果没有 start_date，尝试从 start/end 解析
        if not start and start_raw:
            start, _ = parse_date(start_raw)
        if not end and end_raw:
            end, _ = parse_date(end_raw)

        name = f"{edu.get('institution', '')} {edu.get('degree', '')}".strip()
        events.append(TimelineEvent(
            "education", name, start, end,
            s_prec if s_prec != "year" else e_prec,
            {"id": edu.get("id", ""), "area": edu.get("area", "")}
        ))

    # 工作经历
    for work in profile.get("work", []):
        start_raw = work.get("start_date") or work.get("start", "")
        end_raw = work.get("end_date") or work.get("end", "")
        start, s_prec = parse_date(start_raw) if start_raw else ("", "year")
        end, e_prec = parse_date(end_raw) if end_raw else ("", "year")

        name = f"{work.get('organization', '')} {work.get('position', '')}".strip()
        events.append(TimelineEvent(
            "work", name, start, end,
            s_prec if s_prec != "year" else e_prec,
            {"id": work.get("id", ""), "department": work.get("department", "")}
        ))

    # 项目经历
    for proj in profile.get("projects", []):
        start = proj.get("start_date", "")
        end = proj.get("end_date", "")
        if not start and not end:
            continue
        name = proj.get("name", "")
        events.append(TimelineEvent(
            "project", name, start, end,
            proj.get("date_precision", "month"),
            {"id": proj.get("id", ""), "role": proj.get("role", "")}
        ))

    # GitHub 仓库
    for repo in profile.get("github_repos", []):
        analysis = repo.get("contribution_analysis", {})
        start = analysis.get("first_commit", "")
        end = analysis.get("last_commit", "")
        if not start:
            start = repo.get("created_at", "")
        name = repo.get("name", repo.get("repo_full_name", ""))
        events.append(TimelineEvent(
            "github_repo", name, start, end, "day",
            {"id": repo.get("id", ""), "stars": repo.get("stars", 0)}
        ))

    # 论文
    for pub in profile.get("publications", []):
        date = pub.get("publish_date", "")
        name = pub.get("title", "")
        events.append(TimelineEvent(
            "publication", name, date, "", "day",
            {"id": pub.get("id", ""), "venue": pub.get("venue", ""),
             "citations": pub.get("citations", 0)}
        ))

    # 奖项
    for award in profile.get("awards", []):
        date = award.get("date", "")
        name = award.get("title", "")
        events.append(TimelineEvent(
            "award", name, date, "", "year",
            {"id": award.get("id", ""), "awarder": award.get("awarder", "")}
        ))

    # 按时间排序
    events.sort(key=lambda e: e.sort_key)

    return events


def detect_gaps(events: list[TimelineEvent],
                min_gap_months: int = 3) -> list[dict]:
    """检测时间轴上的空白期。

    参数：
        events: 时间轴事件列表
        min_gap_months: 最小空白月数（默认 3）

    返回：
        空白期列表 [{start, end, gap_months, after_event, before_event}]
    """
    gaps = []
    for i in range(len(events) - 1):
        curr = events[i]
        next_event = events[i + 1]

        if not curr.end or not next_event.start:
            continue

        try:
            end_date = datetime.fromisoformat(curr.end)
            next_start = datetime.fromisoformat(next_event.start)
        except (ValueError, TypeError):
            continue

        gap_days = (next_start - end_date).days
        gap_months = gap_days / 30

        if gap_months >= min_gap_months:
            gaps.append({
                "start": curr.end,
                "end": next_event.start,
                "gap_months": round(gap_months, 1),
                "after_event": curr.name,
                "before_event": next_event.name,
            })

    return gaps
