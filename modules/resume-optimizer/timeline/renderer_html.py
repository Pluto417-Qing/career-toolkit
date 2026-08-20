"""时间轴 HTML 渲染器（Gantt 风格）。

输出纯 HTML+CSS+JS 的时间轴页面，不依赖外部库。
采用横向 Gantt 图布局：
- 顶部水平时间刻度（年份）
- 每个事件一行，用水平条/标记表示其时间跨度
- 短期事件（奖项/论文）用菱形标记
- 长期事件（工作/教育/项目）用条形
- 支持类别过滤、悬停详情、空白期高亮
"""

from datetime import datetime
from typing import Any
from .parser import TimelineEvent


# 类别颜色映射
CATEGORY_COLORS = {
    "education": "#3B82F6",
    "work": "#F97316",
    "project": "#22C55E",
    "github_repo": "#A855F7",
    "publication": "#EF4444",
    "award": "#EAB308",
}

CATEGORY_LABELS = {
    "education": "教育",
    "work": "工作",
    "project": "项目",
    "github_repo": "GitHub",
    "publication": "论文",
    "award": "奖项",
}

CATEGORY_ICONS = {
    "education": "🎓",
    "work": "💼",
    "project": "🚀",
    "github_repo": "📦",
    "publication": "📄",
    "award": "🏆",
}

# 短期事件类型（使用菱形标记而非条形）
INSTANT_TYPES = {"award", "publication"}


def _to_dt(s: str) -> datetime:
    """ISO 日期字符串 → datetime，失败返回 None。"""
    if not s:
        return None
    try:
        return datetime.fromisoformat(s[:10])
    except (ValueError, TypeError):
        return None


def _fmt(s: str) -> str:
    """格式化日期为 YYYY-MM。"""
    if not s:
        return ""
    return s[:7]


def render_html(events: list[TimelineEvent], user_name: str = "",
                gaps: list[dict] = None) -> str:
    """渲染 Gantt 风格时间轴 HTML。

    参数：
        events: 时间轴事件列表
        user_name: 用户名
        gaps: 空白期列表

    返回：
        HTML 字符串
    """
    gaps = gaps or []

    if not events:
        return "<html><body><p>暂无经历数据</p></body></html>"

    # ─── 计算时间范围 ──────────────────────────────
    today = datetime.now()
    all_dts = []
    for e in events:
        if e.start:
            d = _to_dt(e.start)
            if d:
                all_dts.append(d)
        if e.is_ongoing:
            all_dts.append(today)
        elif e.end:
            d = _to_dt(e.end)
            if d:
                all_dts.append(d)

    min_dt = min(all_dts)
    max_dt = max(all_dts)
    span_seconds = (max_dt - min_dt).total_seconds() or 1

    def _pos(dt: datetime) -> float:
        """datetime → 百分比位置 (0-100)，限制在 0.5-99.5 避免贴边。"""
        if dt is None:
            return 0.0
        return max(0.5, min(99.5,
                            (dt - min_dt).total_seconds() / span_seconds * 100))

    # ─── 按时间倒序排序事件 ──────────────────────────
    sorted_events = sorted(events, key=lambda x: x.sort_key, reverse=True)

    # ─── 生成行（事件 + 空白期 + 年份刻度）──────────
    rows_html = []
    type_counts = {}

    # 年份刻度（横轴）
    year_marks = set()
    for e in events:
        if e.start:
            year_marks.add(int(e.start[:4]))
        if e.end:
            try:
                year_marks.add(int(e.end[:4]))
            except ValueError:
                pass
    # 加入当前年份（如果 ongoing 事件存在）
    if any(e.is_ongoing for e in events):
        year_marks.add(today.year)
    years = sorted(year_marks)

    # 生成事件行
    for e in sorted_events:
        type_counts[e.entry_type] = type_counts.get(e.entry_type, 0) + 1
        color = CATEGORY_COLORS.get(e.entry_type, "#6B7280")
        label = CATEGORY_LABELS.get(e.entry_type, e.entry_type)
        icon = CATEGORY_ICONS.get(e.entry_type, "📌")

        start_dt = _to_dt(e.start) or min_dt
        end_dt = today if e.is_ongoing else (_to_dt(e.end) or start_dt)

        left_pct = _pos(start_dt)
        right_pct = _pos(end_dt)
        width_pct = max(right_pct - left_pct, 0.8)  # 最小宽度

        is_instant = e.entry_type in INSTANT_TYPES or width_pct < 1.5

        # 详情 tooltip
        end_text = "至今" if e.is_ongoing else _fmt(e.end)
        start_text = _fmt(e.start) or "?"
        meta_parts = []
        if e.metadata:
            for k, label_m in [("stars", "⭐"), ("citations", "引用"),
                               ("venue", "会议"), ("department", "部门"),
                               ("role", "角色"), ("area", "方向")]:
                v = e.metadata.get(k)
                if v:
                    meta_parts.append(f"{label_m}: {v}")
        meta_str = " · ".join(meta_parts)

        bar_class = "gantt-bar instant" if is_instant else "gantt-bar"
        rows_html.append(f"""
        <div class="gantt-row" data-category="{e.entry_type}">
            <div class="gantt-label">
                <span class="row-icon">{icon}</span>
                <span class="row-name" title="{e.name}">{e.name}</span>
                <span class="row-cat" style="color: {color}">{label}</span>
            </div>
            <div class="gantt-track">
                <div class="{bar_class}" style="
                    left: {left_pct:.2f}%;
                    width: {width_pct:.2f}%;
                    background: {color};
                    border-color: {color};
                " data-tooltip="{start_text} → {end_text}{(' · ' + meta_str) if meta_str else ''}">
                    <span class="bar-label">{start_text}</span>
                </div>
            </div>
        </div>""")

    # 空白期高亮（覆盖在背景上）
    gap_overlays = []
    for g in gaps:
        g_start = _to_dt(g["start"])
        g_end = _to_dt(g["end"])
        if not g_start or not g_end:
            continue
        g_left = _pos(g_start)
        g_width = _pos(g_end) - g_left
        gap_overlays.append(
            f'<div class="gap-overlay" style="left: {g_left:.2f}%; '
            f'width: {g_width:.2f}%" '
            f'title="空白期 {g["gap_months"]} 个月"></div>'
        )

    # ─── 年份刻度横轴 ────────────────────────────────
    year_ticks = []
    for y in years:
        y_dt = datetime(y, 1, 1)
        y_pos = _pos(y_dt)
        year_ticks.append(
            f'<div class="year-tick" style="left: {y_pos:.2f}%">'
            f'<div class="tick-line"></div>'
            f'<div class="tick-label">{y}</div>'
            f'</div>'
        )

    # ─── 图例 ──────────────────────────────────────
    legend_items = []
    for cat_key, cat_label in CATEGORY_LABELS.items():
        if cat_key in type_counts:
            count = type_counts[cat_key]
            legend_items.append(
                f'<button class="legend-btn active" data-filter="{cat_key}" '
                f'style="border-color: {CATEGORY_COLORS[cat_key]}">'
                f'<span class="legend-dot" style="background: {CATEGORY_COLORS[cat_key]}"></span>'
                f'{cat_label} ({count})'
                f'</button>'
            )

    # ─── 统计 ──────────────────────────────────────
    try:
        span_years = int(max_dt.year) - int(min_dt.year) + 1
    except (ValueError, TypeError):
        span_years = 0

    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{user_name} - 知识库时间轴</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}

        :root {{
            --bg: #f8fafc;
            --card-bg: #ffffff;
            --text: #1e293b;
            --text-muted: #64748b;
            --axis: #cbd5e1;
            --grid: #e2e8f0;
            --shadow: 0 1px 3px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04);
            --shadow-hover: 0 4px 12px rgba(0,0,0,0.12);
            --radius: 8px;
            --label-w: 240px;
            --track-h: 32px;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI",
                         "PingFang SC", "Microsoft YaHei", sans-serif;
            background: var(--bg);
            color: var(--text);
            padding: 24px 16px;
            line-height: 1.5;
        }}

        .container {{ max-width: 1100px; margin: 0 auto; }}

        /* 头部 */
        .header {{
            text-align: center;
            margin-bottom: 24px;
        }}
        .header h1 {{
            font-size: 24px;
            font-weight: 700;
            margin-bottom: 4px;
        }}
        .header .subtitle {{
            color: var(--text-muted);
            font-size: 13px;
        }}

        /* 统计面板 */
        .stats {{
            display: flex;
            gap: 12px;
            margin-bottom: 20px;
            justify-content: center;
            flex-wrap: wrap;
        }}
        .stat-card {{
            background: var(--card-bg);
            padding: 10px 20px;
            border-radius: var(--radius);
            box-shadow: var(--shadow);
            text-align: center;
            min-width: 90px;
        }}
        .stat-num {{ font-size: 22px; font-weight: 700; }}
        .stat-label {{ font-size: 11px; color: var(--text-muted); margin-top: 2px; }}

        /* 图例 */
        .legend-bar {{
            display: flex;
            gap: 8px;
            justify-content: center;
            flex-wrap: wrap;
            margin-bottom: 24px;
        }}
        .legend-btn {{
            border: 2px solid #ccc;
            background: var(--card-bg);
            padding: 5px 14px;
            border-radius: 16px;
            font-size: 12px;
            cursor: pointer;
            transition: all 0.2s;
            display: flex;
            align-items: center;
            gap: 6px;
        }}
        .legend-btn:not(.active) {{ opacity: 0.4; text-decoration: line-through; }}
        .legend-dot {{
            width: 9px; height: 9px; border-radius: 50%;
            display: inline-block;
        }}

        /* Gantt 主体 */
        .gantt {{
            background: var(--card-bg);
            border-radius: var(--radius);
            box-shadow: var(--shadow);
            padding: 16px 20px 20px;
            overflow: visible;
        }}

        /* 年份刻度 */
        .year-axis {{
            position: relative;
            margin-left: var(--label-w);
            height: 28px;
            border-bottom: 1px solid var(--axis);
            margin-bottom: 8px;
            overflow: visible;
        }}
        .year-tick {{
            position: absolute;
            top: 0;
            width: 40px;
            text-align: center;
            transform: translateX(-50%);
        }}
        .year-tick:first-child {{ transform: translateX(0); text-align: left; }}
        .year-tick:last-child {{ transform: translateX(-100%); text-align: right; }}
        .tick-line {{
            width: 1px;
            height: 8px;
            background: var(--axis);
            margin: 0 auto;
        }}
        .tick-label {{
            font-size: 11px;
            color: var(--text-muted);
            margin-top: 2px;
            font-weight: 500;
        }}

        /* 背景网格 + 覆盖层容器（对齐 track 区域）*/
        .track-overlay {{
            position: absolute;
            top: 36px;  /* 避开 year-axis */
            left: var(--label-w);
            right: 0;
            bottom: 0;
            pointer-events: none;
            z-index: 0;
        }}
        .grid-line {{
            position: absolute;
            top: 0;
            bottom: 0;
            width: 1px;
            background: var(--grid);
        }}

        /* 空白期覆盖层 */
        .gap-overlay {{
            position: absolute;
            top: 0;
            bottom: 0;
            background: repeating-linear-gradient(
                45deg,
                rgba(254, 243, 199, 0.5),
                rgba(254, 243, 199, 0.5) 6px,
                rgba(254, 243, 199, 0.2) 6px,
                rgba(254, 243, 199, 0.2) 12px
            );
            border-left: 2px dashed #F59E0B;
            border-right: 2px dashed #F59E0B;
        }}

        /* Gantt 行 */
        .gantt-rows {{
            position: relative;
        }}
        .gantt-row {{
            display: flex;
            align-items: center;
            height: var(--track-h);
            margin-bottom: 4px;
            position: relative;
            z-index: 2;
        }}
        .gantt-row.hidden {{ display: none; }}

        .gantt-label {{
            width: var(--label-w);
            flex-shrink: 0;
            display: flex;
            align-items: center;
            gap: 6px;
            padding-right: 12px;
            font-size: 12px;
            overflow: hidden;
        }}
        .row-icon {{ font-size: 14px; flex-shrink: 0; }}
        .row-name {{
            flex: 1;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            color: var(--text);
            font-weight: 500;
        }}
        .row-cat {{
            font-size: 10px;
            flex-shrink: 0;
            opacity: 0.7;
        }}

        .gantt-track {{
            flex: 1;
            position: relative;
            height: var(--track-h);
            background: linear-gradient(to right, transparent 0, transparent calc(100% - 1px), var(--grid) calc(100% - 1px));
            background-size: 10% 100%;
        }}

        /* Gantt 条 */
        .gantt-bar {{
            position: absolute;
            top: 4px;
            height: calc(var(--track-h) - 8px);
            border-radius: 4px;
            min-width: 8px;
            cursor: pointer;
            transition: transform 0.15s, box-shadow 0.15s;
            display: flex;
            align-items: center;
            padding: 0 6px;
            box-shadow: 0 1px 2px rgba(0,0,0,0.1);
            z-index: 3;
        }}
        .gantt-bar:hover {{
            transform: scaleY(1.15);
            box-shadow: var(--shadow-hover);
            z-index: 5;
        }}
        .gantt-bar.instant {{
            width: 14px !important;
            height: 14px !important;
            top: 9px;
            border-radius: 50%;
            transform: rotate(45deg);
            border: 2px solid;
            background: transparent !important;
            padding: 0;
        }}
        .gantt-bar.instant:hover {{
            transform: rotate(45deg) scale(1.2);
        }}
        .bar-label {{
            font-size: 10px;
            color: white;
            white-space: nowrap;
            font-weight: 500;
            text-shadow: 0 1px 1px rgba(0,0,0,0.2);
        }}
        .gantt-bar.instant .bar-label {{ display: none; }}

        /* Tooltip */
        .gantt-bar[data-tooltip]:hover::after {{
            content: attr(data-tooltip);
            position: absolute;
            bottom: calc(100% + 6px);
            left: 50%;
            transform: translateX(-50%);
            background: #1e293b;
            color: white;
            padding: 6px 10px;
            border-radius: 4px;
            font-size: 11px;
            white-space: nowrap;
            z-index: 100;
            box-shadow: 0 2px 8px rgba(0,0,0,0.2);
            pointer-events: none;
        }}
        .gantt-bar[data-tooltip]:hover::before {{
            content: '';
            position: absolute;
            bottom: calc(100% + 1px);
            left: 50%;
            transform: translateX(-50%);
            border: 5px solid transparent;
            border-top-color: #1e293b;
            z-index: 100;
            pointer-events: none;
        }}

        /* "今天" 标记 */
        .today-marker {{
            position: absolute;
            top: 0;
            bottom: 0;
            width: 3px;
            background: #EF4444;
            z-index: 10;
            box-shadow: 0 0 6px rgba(239, 68, 68, 0.6);
            pointer-events: none;
        }}
        .today-marker::before {{
            content: '今天';
            position: absolute;
            top: 4px;
            left: 50%;
            transform: translateX(-50%);
            font-size: 10px;
            color: white;
            background: #EF4444;
            padding: 2px 8px;
            border-radius: 10px;
            font-weight: 600;
            white-space: nowrap;
            box-shadow: 0 1px 3px rgba(0,0,0,0.2);
        }}

        /* 空白期图例 */
        .gap-legend {{
            display: flex;
            gap: 8px;
            justify-content: center;
            margin-top: 16px;
            font-size: 11px;
            color: var(--text-muted);
        }}
        .gap-legend-item {{
            display: flex;
            align-items: center;
            gap: 4px;
        }}
        .gap-legend-swatch {{
            width: 14px;
            height: 10px;
            background: repeating-linear-gradient(
                45deg,
                rgba(254, 243, 199, 0.8),
                rgba(254, 243, 199, 0.8) 3px,
                rgba(254, 243, 199, 0.3) 3px,
                rgba(254, 243, 199, 0.3) 6px
            );
            border: 1px dashed #F59E0B;
        }}

        /* 响应式 */
        @media (max-width: 700px) {{
            :root {{ --label-w: 140px; }}
            .row-cat {{ display: none; }}
            .bar-label {{ display: none; }}
            .gantt {{ padding: 12px; overflow-x: auto; }}
            .container {{ min-width: 600px; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{user_name}</h1>
            <div class="subtitle">知识库时间轴 · {_fmt(min_dt.isoformat())} — {_fmt(max_dt.isoformat())}</div>
        </div>

        <div class="stats">
            <div class="stat-card">
                <div class="stat-num">{len(events)}</div>
                <div class="stat-label">总经历</div>
            </div>
            <div class="stat-card">
                <div class="stat-num">{len(gaps)}</div>
                <div class="stat-label">空白期</div>
            </div>
            <div class="stat-card">
                <div class="stat-num">{span_years}</div>
                <div class="stat-label">跨度(年)</div>
            </div>
            <div class="stat-card">
                <div class="stat-num">{len(type_counts)}</div>
                <div class="stat-label">类别</div>
            </div>
        </div>

        <div class="legend-bar">
            {''.join(legend_items)}
        </div>

        <div class="gantt">
            <div class="year-axis">
                {''.join(year_ticks)}
            </div>

            <div class="gantt-rows">
                <!-- 背景网格 + 空白期 + 今天标记（统一对齐 track 区域）-->
                <div class="track-overlay">
                    {''.join(f'<div class="grid-line" style="left: {_pos(datetime(y, 1, 1)):.2f}%"></div>' for y in years)}
                    {''.join(gap_overlays)}
                    <div class="today-marker" style="left: {_pos(today):.2f}%" title="今天"></div>
                </div>

                <!-- 事件行 -->
                {''.join(rows_html)}
            </div>
        </div>

        <div class="gap-legend">
            <div class="gap-legend-item">
                <div class="gap-legend-swatch"></div>
                <span>空白期（{len(gaps)} 个）</span>
            </div>
            <div class="gap-legend-item">
                <span>● 短期事件</span>
            </div>
            <div class="gap-legend-item">
                <span>▬ 持续事件</span>
            </div>
        </div>
    </div>

    <script>
        // 类别过滤
        document.querySelectorAll('.legend-btn').forEach(btn => {{
            btn.addEventListener('click', () => {{
                btn.classList.toggle('active');
                const activeCats = Array.from(document.querySelectorAll('.legend-btn.active'))
                    .map(b => b.dataset.filter);
                document.querySelectorAll('.gantt-row').forEach(row => {{
                    const cat = row.dataset.category;
                    row.classList.toggle('hidden',
                        activeCats.length > 0 && !activeCats.includes(cat));
                }});
            }});
        }});
    </script>
</body>
</html>"""
