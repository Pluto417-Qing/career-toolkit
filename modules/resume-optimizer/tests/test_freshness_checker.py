"""新鲜度检查器测试。"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from freshness.freshness_checker import FreshnessChecker
from profile.profile_manager import ProfileManager


class TestFreshnessChecker(unittest.TestCase):
    """FreshnessChecker 测试。"""

    def setUp(self):
        import tempfile
        self.temp_dir = tempfile.mkdtemp()
        self.pm = ProfileManager(self.temp_dir)
        self.checker = FreshnessChecker(self.pm, threshold_days=30)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_check_fresh_profile(self):
        """测试全新信息库（无外部数据）的新鲜度。"""
        self.pm.create_profile("test", {
            "basics": {"name": "Test"},
        })
        result = self.checker.check("test")
        # 没有外部数据，应该没有过期条目
        self.assertTrue(result["is_fresh"])
        self.assertEqual(result["stale_count"], 0)

    def test_check_stale_github_repos(self):
        """测试 GitHub 仓库过期检测。"""
        self.pm.create_profile("test", {
            "basics": {"name": "Test"},
            "github_repos": [
                {
                    "id": "gh_1",
                    "repo_full_name": "user/repo1",
                    "last_checked": "2026-01-01T00:00:00Z",
                    "source": "github_import",
                },
            ],
        })
        result = self.checker.check("test")
        self.assertFalse(result["is_fresh"])
        self.assertEqual(result["stale_count"], 2)  # repo + meta
        types = [e["type"] for e in result["stale_entries"]]
        self.assertIn("github_repos", types)
        self.assertIn("meta", types)

    def test_check_stale_publications(self):
        """测试论文过期检测。"""
        self.pm.create_profile("test", {
            "basics": {"name": "Test"},
            "publications": [
                {
                    "id": "pub_1",
                    "title": "Test Paper",
                    "last_checked": "2026-01-01T00:00:00Z",
                    "source": "paper_import",
                },
            ],
        })
        result = self.checker.check("test")
        self.assertFalse(result["is_fresh"])
        types = [e["type"] for e in result["stale_entries"]]
        self.assertIn("publications", types)

    def test_check_and_prompt_fresh(self):
        """测试新鲜时自动跳过。"""
        self.pm.create_profile("test", {
            "basics": {"name": "Test"},
        })
        result = self.checker.check_and_prompt("test")
        self.assertEqual(result["action"], "skip")
        self.assertIn("新鲜期", result["message"])

    def test_check_and_prompt_stale_auto_skip(self):
        """测试过期时 auto_skip=True。"""
        self.pm.create_profile("test", {
            "basics": {"name": "Test"},
            "github_repos": [
                {
                    "repo_full_name": "user/repo1",
                    "last_checked": "2026-01-01T00:00:00Z",
                    "source": "github_import",
                },
            ],
        })
        result = self.checker.check_and_prompt("test", auto_skip=True)
        self.assertEqual(result["action"], "skip")
        self.assertIn("自动跳过", result["message"])

    def test_check_and_prompt_stale_interactive(self):
        """测试过期时交互提示。"""
        self.pm.create_profile("test", {
            "basics": {"name": "Test"},
            "github_repos": [
                {
                    "repo_full_name": "user/repo1",
                    "last_checked": "2026-01-01T00:00:00Z",
                    "source": "github_import",
                },
            ],
        })
        result = self.checker.check_and_prompt("test")
        self.assertEqual(result["action"], "prompt")
        self.assertIn("过期", result["message"])
        self.assertIn("刷新", result["message"])

    def test_custom_threshold(self):
        """测试自定义阈值。"""
        import datetime
        now = datetime.datetime.now(datetime.timezone.utc)

        # 10 天前
        recent = (now - datetime.timedelta(days=10)).isoformat()
        self.pm.create_profile("test", {
            "basics": {"name": "Test"},
            "github_repos": [
                {
                    "repo_full_name": "user/repo1",
                    "last_checked": recent,
                    "source": "github_import",
                },
            ],
        })

        # 阈值 5 天 → 应该过期
        checker = FreshnessChecker(self.pm, threshold_days=5)
        result = checker.check("test")
        self.assertFalse(result["is_fresh"])

        # 阈值 30 天 → 不应该过期（除了 meta）
        checker = FreshnessChecker(self.pm, threshold_days=30)
        result = checker.check("test")
        # meta.last_sync_check 从未设置，所以仍然有 1 个过期
        stale_types = [e["type"] for e in result["stale_entries"]]
        self.assertNotIn("github_repos", stale_types)
        self.assertIn("meta", stale_types)


if __name__ == "__main__":
    unittest.main()
