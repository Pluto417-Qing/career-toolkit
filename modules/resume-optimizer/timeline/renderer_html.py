"""时间轴 HTML 渲染器。

输出纯 HTML+CSS+JS 的时间轴页面，不依赖外部库。
"""

from typing import Any
from .parser import TimelineEvent


# 类别颜色映射
CATEGORY_COLORS = {
    "education": "#4A90D9",
    "work": "#E67E22",
    "project": "#27AE60",
    "github_repo": "#8E44AD",
    "publication": "#C0392B",
    "award": "#F39C12",
}

CATEGORY_LABELS = {
    "education": "教育",
    "work": "工作",
    "project": "项目",
    "github_repo": "GitHub",
    "publication": "论文",
    "award": "奖项",
}


def render_html(events: list[TimelineEvent], user_name: str = "",
                gaps: list[dict] = None) -> str:
    """渲染时间轴 HTML。

    参数：
        events: 时间轴事件列表
        user_name: 用户名
        gaps: 空白期列表

    返回：
        HTML 字符串
    """
    gaps = gaps or []

    # 确定时间范围
    if not events:
        return "<html><body><p>暂无经历数据</p></body></html>"

    all_dates = []
    for e in events:
        if e.start:
            all_dates.append(e.start[:7])  # YYYY-MM
        if e.end:
            all_dates.append(e.end[:7])
    all_dates.sort()
    min_date = all_dates[0][:4] if all_dates else "2020"
    max_date = all_dates[-1][:4] if all_dates else "2026"

    # 生成事件卡片
    cards_html = []
    for e in sorted(events, key=lambda x: x.sort_key, reverse=True):
        color = CATEGORY_COLORS.get(e.entry_type, "#999")
        label = CATEGORY_LABELS.get(e.entry_type, e.entry_type)
        end_text = "至今" if e.is_ongoing else (e.end[:7] if e.end else "")
        meta_html = ""
        if e.metadata:
            meta_parts = []
            if e.metadata.get("stars"):
                meta_parts.append(f"⭐ {e.metadata['stars']}")
            if e.metadata.get("citations"):
                meta_parts.append(f"引用 {e.metadata['citations']}")
            if e.metadata.get("venue"):
                meta_parts.append(e.metadata["venue"])
            if e.metadata.get("area"):
                meta_parts.append(e.metadata["area"])
            if meta_parts:
                meta_html = f'<span class="meta">{ " | ".join(meta_parts)}</span>'

        cards_html.append(f"""
        <div class="timeline-item" style="border-left-color: {color}">
            <div class="item-header">
                <span class="category-tag" style="background: {color}">{label}</span>
                <span class="item-name">{e.name}</span>
            </div>
            <div class="item-date">
                {e.start[:7] if e.start else "?"} → {end_text}
            </div>
            {meta_html}
        </div>""")

    # 生成空白期提示
    gaps_html = []
    for g in gaps:
        gaps_html.append(f"""
        <div class="gap-warning">
            ⚠️ 空白期 {g['gap_months']} 个月（{g['start'][:7]} → {g['end'][:7]}）
            <span class="gap-detail">{g['after_event']} → {g['before_event']}</span>
        </div>""")

    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{user_name} - 知识库时间轴</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            background: #f5f5f5; color: #333; padding: 20px;
        }}
        h1 {{ margin-bottom: 20px; color: #2c3e50; }}
        .timeline {{ max-width: 800px; margin: 0 auto; }}
        .timeline-item {{
            background: white; margin-bottom: 12px; padding: 16px;
            border-radius: 8px; border-left: 4px solid #999;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}
        .item-header {{ display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }}
        .category-tag {{
            color: white; padding: 2px 10px; border-radius: 12px;
            font-size: 12px; font-weight: bold;
        }}
        .item-name {{ font-weight: 600; font-size: 15px; }}
        .item-date {{ color: #7f8c8d; font-size: 13px; margin-bottom: 4px; }}
        .meta {{ display: block; color: #95a5a6; font-size: 12px; margin-top: 4px; }}
        .gap-warning {{
            background: #fff3cd; border: 1px solid #ffeaa7; border-radius: 6px;
            padding: 10px 16px; margin-bottom: 8px; font-size: 13px;
        }}
        .gap-detail {{ color: #7f8c8d; font-size: 12px; margin-left: 8px; }}
        .legend {{
            display: flex; gap: 15px; margin-bottom: 20px; flex-wrap: wrap;
        }}
        .legend-item {{ display: flex; align-items: center; gap: 5px; font-size: 13px; }}
        .legend-color {{ width: 12px; height: 12px; border-radius: 3px; }}
        .stats {{
            display: flex; gap: 20px; margin-bottom: 20px; flex-wrap: wrap;
        }}
        .stat-box {{
            background: white; padding: 12px 20px; border-radius: 8px;
            text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}
        .stat-number {{ font-size: 24px; font-weight: bold; color: #2c3e50; }}
        .stat-label {{ font-size: 12px; color: #7f8c8d; }}
    </style>
</head>
<body>
    <h1>{user_name} - 知识库时间轴</h1>

    <div class="stats">
        <div class="stat-box"><div class="stat-number">{len(events)}</div><div class="stat-label">总经历</div></div>
        <div class="stat-box"><div class="stat-number">{len(gaps)}</div><div class="stat-label">空白期</div></div>
        <div class="stat-box"><div class="stat-number">{min_date}-{max_date}</div><div class="stat-label">时间跨度</div></div>
    </div>

    <div class="legend">
        {''.join(f'<div class="legend-item"><div class="legend-color" style="background: {c}"></div>{l}</div>' for l, c in CATEGORY_LABELS.items() if c in CATEGORY_COLORS)}
    </div>

    {''.join(gaps_html) if gaps else ''}

    <div class="timeline">
        {''.join(cards_html)}
    </div>
</body>
</html>"""
