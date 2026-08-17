"""新鲜度检查器。

在每次 build_resume 和 update 时检查外部数据是否过期。
不自动更新，只生成报告让用户选择。
"""

import datetime
from typing import Any, Optional

from profile.profile_manager import ProfileManager


class FreshnessChecker:
    """新鲜度检查器。"""

    def __init__(self, profile_manager: ProfileManager = None,
                 threshold_days: int = 30):
        """初始化。

        参数：
            profile_manager: 信息库管理器
            threshold_days: 过期阈值天数
        """
        self.pm = profile_manager or ProfileManager()
        self.threshold_days = threshold_days

    def check(self, user_id: str) -> dict:
        """检查用户信息库的新鲜度。

        参数：
            user_id: 用户 ID

        返回：
            {
                "is_fresh": bool,         # 是否全部新鲜
                "stale_count": int,        # 过期条目数
                "stale_entries": list,     # 过期条目详情
                "last_sync_check": str,    # 上次全局同步时间
                "recommendation": str,     # 建议操作
            }
        """
        stale = self.pm.check_freshness(user_id, self.threshold_days)

        profile = self.pm.load_profile(user_id)
        last_sync = (profile or {}).get("meta", {}).get("last_sync_check", "")

        is_fresh = len(stale) == 0

        if is_fresh:
            recommendation = "所有数据在新鲜期内，可以直接生成简历"
        else:
            recommendation = (
                f"检测到 {len(stale)} 个可能过期的条目，"
                "建议先更新再生成简历"
            )

        return {
            "is_fresh": is_fresh,
            "stale_count": len(stale),
            "stale_entries": stale,
            "last_sync_check": last_sync,
            "recommendation": recommendation,
        }

    def check_and_prompt(self, user_id: str,
                         auto_skip: bool = False) -> dict:
        """检查新鲜度并生成交互提示信息。

        参数：
            user_id: 用户 ID
            auto_skip: 是否自动跳过（用于非交互场景）

        返回：
            {
                "report": check() 的结果,
                "action": "skip" | "prompt" | "update_all" | "selective",
                "message": str,
            }
        """
        report = self.check(user_id)

        if report["is_fresh"]:
            return {
                "report": report,
                "action": "skip",
                "message": "✅ 所有外部数据在新鲜期内",
            }

        if auto_skip:
            return {
                "report": report,
                "action": "skip",
                "message": (
                    f"⚠️  检测到 {report['stale_count']} 个过期条目，"
                    "已自动跳过（非交互模式）"
                ),
            }

        # 生成交互提示
        lines = [
            f"\n📊 检测到 {report['stale_count']} 个可能过期的条目：",
        ]
        for entry in report["stale_entries"]:
            days = entry.get("days_since_check", -1)
            if days >= 0:
                time_str = f"{days} 天前"
            else:
                time_str = "从未检查"
            lines.append(
                f"   - [{entry['type']}] {entry['name']} ({time_str})"
            )
        lines.append("\n   是否刷新外部数据？"
                     "[全部刷新 / 逐个选择 / 跳过]")

        return {
            "report": report,
            "action": "prompt",
            "message": "\n".join(lines),
        }
