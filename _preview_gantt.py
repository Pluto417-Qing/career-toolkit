"""临时预览脚本：生成 Gantt 风格 timeline 示例 HTML。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "modules" / "resume-optimizer"))

from timeline.parser import TimelineEvent
from timeline.renderer_html import render_html


def main():
    events = [
        TimelineEvent("education", "清华大学 计算机科学 本科",
                      "2017-09-01", "2021-06-30", "month",
                      {"area": "计算机科学"}),
        TimelineEvent("award", "ACM-ICPC 区域赛银牌",
                      "2019-11-15", "", "day",
                      {"awarder": "ACM"}),
        TimelineEvent("work", "字节跳动 后端工程师",
                      "2021-07-01", "2023-08-31", "month",
                      {"department": "抖音电商", "role": "中级"}),
        TimelineEvent("project", "分布式订单系统重构",
                      "2022-03-01", "2022-12-31", "month",
                      {"role": "技术负责人"}),
        TimelineEvent("github_repo", "awesome-rs 高星开源项目",
                      "2022-06-01", "2024-05-20", "day",
                      {"stars": 2840}),
        TimelineEvent("publication", "基于图神经网络的推荐冷启动研究",
                      "2023-09-10", "", "day",
                      {"venue": "KDD'23", "citations": 47}),
        TimelineEvent("work", "Google 软件工程师",
                      "2023-10-01", "", "month",
                      {"department": "Search", "role": "L4"}),
        TimelineEvent("project", "多模态搜索原型 R&D",
                      "2024-02-01", "2024-08-31", "month",
                      {"role": "Tech Lead"}),
    ]

    gaps = [
        {
            "start": "2023-08-31",
            "end": "2023-10-01",
            "gap_months": 1.1,
            "after_event": "字节跳动 后端工程师",
            "before_event": "Google 软件工程师",
        },
        {
            "start": "2024-08-31",
            "end": "2024-10-15",
            "gap_months": 1.5,
            "after_event": "多模态搜索原型 R&D",
            "before_event": "(无后续事件)",
        },
    ]

    html = render_html(events, user_name="张三", gaps=gaps)
    out = Path(__file__).parent / "output" / "timeline_gantt_preview.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"✅ 已生成 Gantt 预览：{out.absolute()}")


if __name__ == "__main__":
    main()
