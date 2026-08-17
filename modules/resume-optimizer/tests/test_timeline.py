"""时间轴模块测试。"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from timeline.parser import (
    TimelineEvent, parse_date, parse_period,
    extract_timeline_events, detect_gaps
)
from timeline.renderer_html import render_html


class TestParser(unittest.TestCase):
    """时间轴解析器测试。"""

    def test_parse_date_yyyy_mm(self):
        self.assertEqual(parse_date("2021.07"), ("2021-07-01", "month"))
        self.assertEqual(parse_date("2021-07"), ("2021-07-01", "month"))

    def test_parse_date_yyyy_mm_dd(self):
        self.assertEqual(parse_date("2021-07-15"), ("2021-07-15", "day"))

    def test_parse_date_chinese(self):
        self.assertEqual(parse_date("2021年7月"), ("2021-07-01", "month"))
        self.assertEqual(parse_date("2021年"), ("2021-01-01", "year"))

    def test_parse_date_year_only(self):
        self.assertEqual(parse_date("2021"), ("2021-01-01", "year"))

    def test_parse_date_zhijin(self):
        """测试'至今'。"""
        self.assertEqual(parse_date("至今"), ("", "month"))
        self.assertEqual(parse_date("current"), ("", "month"))

    def test_parse_period(self):
        start, end, prec = parse_period("2021.07 - 2023.06")
        self.assertEqual(start, "2021-07-01")
        self.assertEqual(end, "2023-06-01")
        self.assertEqual(prec, "month")

    def test_parse_period_ongoing(self):
        start, end, prec = parse_period("2021.07 - 至今")
        self.assertEqual(start, "2021-07-01")
        self.assertEqual(end, "")
        self.assertEqual(prec, "month")

    def test_extract_events(self):
        """测试从 Profile 提取事件。"""
        profile = {
            "basics": {"name": "Test"},
            "education": [
                {"institution": "清华", "degree": "本科",
                 "start": "2017.09", "end": "2021.06"}
            ],
            "work": [
                {"organization": "字节", "position": "前端",
                 "start": "2021.07", "end": "至今"}
            ],
            "github_repos": [
                {"name": "mini-react", "repo_full_name": "user/mini-react",
                 "contribution_analysis": {
                     "first_commit": "2024-01-20",
                     "last_commit": "2026-07-20",
                 },
                 "stars": 520}
            ],
            "publications": [
                {"title": "Test Paper", "publish_date": "2025-06-15",
                 "venue": "ICML", "citations": 12}
            ],
            "awards": [
                {"title": "ACM 银奖", "date": "2020"}
            ],
        }

        events = extract_timeline_events(profile)
        self.assertEqual(len(events), 5)

        # 验证类型
        types = [e.entry_type for e in events]
        self.assertIn("education", types)
        self.assertIn("work", types)
        self.assertIn("github_repo", types)
        self.assertIn("publication", types)
        self.assertIn("award", types)

        # 验证排序（按时间升序）
        starts = [e.start for e in events if e.start]
        self.assertEqual(starts, sorted(starts))

        # 验证 ongoing
        work_event = [e for e in events if e.entry_type == "work"][0]
        self.assertTrue(work_event.is_ongoing)

    def test_detect_gaps(self):
        """测试空白期检测。"""
        events = [
            TimelineEvent("education", "清华", "2017-09-01", "2021-06-30"),
            TimelineEvent("work", "字节", "2021-07-01", "2022-03-01"),
            # 空白 3 个月
            TimelineEvent("work", "阿里", "2022-06-01", ""),
        ]

        gaps = detect_gaps(events, min_gap_months=3)
        self.assertEqual(len(gaps), 1)
        self.assertGreaterEqual(gaps[0]["gap_months"], 3.0)
        self.assertLess(gaps[0]["gap_months"], 4.0)

    def test_detect_no_gaps(self):
        """测试无空白期。"""
        events = [
            TimelineEvent("work", "A", "2021-01-01", "2021-06-01"),
            TimelineEvent("work", "B", "2021-06-02", ""),
        ]
        gaps = detect_gaps(events, min_gap_months=3)
        self.assertEqual(len(gaps), 0)


class TestRendererHTML(unittest.TestCase):
    """HTML 渲染器测试。"""

    def test_render_basic(self):
        """测试基本 HTML 渲染。"""
        events = [
            TimelineEvent("education", "清华", "2017-09-01", "2021-06-30"),
            TimelineEvent("work", "字节", "2021-07-01", ""),
        ]
        html = render_html(events, user_name="张三")
        self.assertIn("张三", html)
        self.assertIn("清华", html)
        self.assertIn("字节", html)
        self.assertIn("至今", html)
        self.assertIn("timeline-item", html)

    def test_render_empty(self):
        """测试空事件列表。"""
        html = render_html([], user_name="Test")
        self.assertIn("暂无", html)

    def test_render_with_gaps(self):
        """测试带空白期的渲染。"""
        events = [
            TimelineEvent("work", "A", "2021-01-01", "2021-06-01"),
            TimelineEvent("work", "B", "2021-10-01", ""),
        ]
        gaps = detect_gaps(events, min_gap_months=3)
        html = render_html(events, user_name="Test", gaps=gaps)
        self.assertIn("空白期", html)
        self.assertIn("gap-warning", html)

    def test_render_github_repo(self):
        """测试 GitHub 仓库渲染。"""
        events = [
            TimelineEvent("github_repo", "mini-react",
                         "2024-01-20", "2026-07-20",
                         metadata={"stars": 520}),
        ]
        html = render_html(events, user_name="Test")
        self.assertIn("mini-react", html)
        self.assertIn("520", html)

    def test_render_publication(self):
        """测试论文渲染。"""
        events = [
            TimelineEvent("publication", "Test Paper",
                         "2025-06-15", "",
                         metadata={"citations": 12, "venue": "ICML"}),
        ]
        html = render_html(events, user_name="Test")
        self.assertIn("Test Paper", html)
        self.assertIn("ICML", html)
        self.assertIn("12", html)


if __name__ == "__main__":
    unittest.main()
