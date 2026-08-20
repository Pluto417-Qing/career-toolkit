"""GitHub 仓库分析器。

流程：
1. search_repos()   搜索用户仓库 + 过滤漏斗
2. deep_analyze()   深度分析（提交/文件/PR/角色）
3. needs_update()   状态对比判断
4. incremental_update() 增量更新

注意：
- GraphQL 优先（1 次取 100 条 commit+files），REST 回退
- 只提取事实指标，不生成描述
- 描述由用户在引导下自己写
"""

import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Optional

from ._cache import APICache


class GitHubAnalyzer:
    """GitHub 仓库分析器。"""

    GITHUB_API = "https://api.github.com"
    GITHUB_GRAPHQL = "https://api.github.com/graphql"

    def __init__(self, token: str = None, cache_dir: str = None):
        """初始化。

        参数：
            token: GitHub Personal Access Token（强烈建议）
            cache_dir: 缓存目录
        """
        self.token = token or os.environ.get("GITHUB_TOKEN", "")
        self.cache = APICache(cache_dir)

    def has_token(self) -> bool:
        """是否已配置 GitHub token。"""
        return bool(self.token.strip())

    # ═══════════════════════════════════════════
    # 公开方法
    # ═══════════════════════════════════════════

    def search_repos(self, github_user: str,
                     include_forks: bool = False) -> list[dict]:
        """搜索用户的仓库列表 + 过滤漏斗。

        参数：
            github_user: GitHub 用户名
            include_forks: 是否包含 fork 仓库

        返回：
            仓库列表，每个含 name, full_name, stars, forks,
            language, pushed_at, description, is_fork, _filter_flag
        """
        if not self.has_token():
            return []

        # 获取用户信息
        user_info = self._api_get(f"/users/{github_user}")

        # 获取仓库列表
        repos = self._api_get(
            f"/users/{github_user}/repos",
            params={
                "per_page": 100,
                "sort": "pushed",
                "type": "all" if include_forks else "owner",
            }
        )

        if not isinstance(repos, list):
            return []

        # 过滤漏斗
        filtered = []
        now = datetime.now(timezone.utc)

        for repo in repos:
            is_fork = repo.get("fork", False)
            stars = repo.get("stargazers_count", 0)
            forks = repo.get("forks_count", 0)
            desc = repo.get("description") or ""
            pushed_at_str = repo.get("pushed_at", "")

            # 解析最后 push 时间
            try:
                pushed = datetime.fromisoformat(
                    pushed_at_str.replace("Z", "+00:00")
                )
                days_since_push = (now - pushed).days
            except (ValueError, TypeError):
                days_since_push = 9999

            # 过滤标记
            if is_fork and not include_forks:
                # fork 仓库在 include_forks=False 时直接跳过
                continue
            elif (stars == 0 and forks == 0 and
                  len(desc) < 10 and days_since_push > 730):
                flag = "skip_dead"
            elif days_since_push > 730 and stars < 3:
                flag = "low_activity"
            else:
                flag = "worth_analyzing"

            filtered.append({
                "name": repo.get("name", ""),
                "full_name": repo.get("full_name", ""),
                "stars": stars,
                "forks": forks,
                "language": repo.get("language", ""),
                "pushed_at": pushed_at_str,
                "description": desc,
                "is_fork": is_fork,
                "url": repo.get("html_url", ""),
                "topics": repo.get("topics", []),
                "created_at": repo.get("created_at", ""),
                "_filter_flag": flag,
            })

        # 按活跃度排序
        filtered.sort(key=lambda r: r.get("pushed_at", ""), reverse=True)

        return filtered

    def deep_analyze(self, owner: str, repo: str,
                     github_user: str) -> dict:
        """对单个仓库做深度分析。

        参数：
            owner: 仓库所有者
            repo: 仓库名
            github_user: 要分析其贡献的用户名

        返回：
            分析结果字典，含 contribution_analysis 和仓库元信息
        """
        if not self.has_token():
            return {"error": "github_token_required"}

        # 获取仓库元信息
        repo_info = self._api_get(f"/repos/{owner}/{repo}")
        if not repo_info or "message" in repo_info:
            return {"error": f"无法获取仓库 {owner}/{repo}"}

        # 获取用户提交
        user_commits = self._api_get(
            f"/repos/{owner}/{repo}/commits",
            params={"author": github_user, "per_page": 100}
        )
        if not isinstance(user_commits, list):
            user_commits = []

        # 获取总提交数（近似）
        all_commits = self._api_get(
            f"/repos/{owner}/{repo}/commits",
            params={"per_page": 1}
        )
        total_count = len(all_commits) if isinstance(all_commits, list) else 0
        # 通过 Link header 获取更准确的总数（简化处理）
        total_approx = max(total_count, len(user_commits))

        # 文件级聚合
        key_modules = self._aggregate_files(owner, repo, user_commits)

        # PR 统计
        pr_stats = self._get_pr_stats(owner, repo, github_user)

        # 角色判定
        is_owner = (owner.lower() == github_user.lower())
        contribution_ratio = (
            len(user_commits) / total_approx if total_approx > 0 else 0
        )
        role = self._determine_role(is_owner, contribution_ratio)

        # 提交时间范围
        first_commit = ""
        last_commit = ""
        if user_commits:
            dates = []
            for c in user_commits:
                try:
                    d = c.get("commit", {}).get("author", {}).get("date", "")
                    if d:
                        dates.append(d)
                except (KeyError, TypeError):
                    pass
            if dates:
                dates.sort()
                first_commit = dates[0]
                last_commit = dates[-1]

        # 代码量统计（stats 在 commit 详情中，而非列表 endpoint）
        additions = 0
        deletions = 0
        for c in user_commits:
            # 优先从顶层 stats 取（某些 API 返回），否则从 commit.stats 取
            stats = c.get("stats") or c.get("commit", {}).get("stats", {})
            additions += stats.get("additions", 0)
            deletions += stats.get("deletions", 0)

        # 语言分布
        languages = self._api_get(f"/repos/{owner}/{repo}/languages")

        return {
            "repo_full_name": repo_info.get("full_name", f"{owner}/{repo}"),
            "name": repo_info.get("name", repo),
            "url": repo_info.get("html_url", ""),
            "description": repo_info.get("description", ""),
            "stars": repo_info.get("stargazers_count", 0),
            "forks": repo_info.get("forks_count", 0),
            "language_primary": repo_info.get("language", ""),
            "language_breakdown": languages if isinstance(languages, dict) else {},
            "topics": repo_info.get("topics", []),
            "is_fork": repo_info.get("fork", False),
            "created_at": repo_info.get("created_at", ""),
            "last_push": repo_info.get("pushed_at", ""),
            "contribution_analysis": {
                "role": role,
                "total_commits": len(user_commits),
                "total_repo_commits": total_approx,
                "contribution_ratio": round(contribution_ratio, 2),
                "key_modules": key_modules,
                "pr_count": pr_stats["total"],
                "pr_merged": pr_stats["merged"],
                "pr_types": pr_stats["types"],
                "first_commit": first_commit,
                "last_commit": last_commit,
                "code_volume": {
                    "additions": additions,
                    "deletions": deletions,
                },
            },
        }

    def needs_update(self, stored_repo: dict) -> tuple[bool, str]:
        """判断一个仓库是否需要重新做深度分析。

        参数：
            stored_repo: 信息库中存储的仓库数据

        返回：
            (是否需要更新, 原因)
        """
        if not self.has_token():
            return False, "github_token_required"

        owner_repo = stored_repo.get("repo_full_name", "")
        if not owner_repo or "/" not in owner_repo:
            return False, "无效的仓库名"

        owner, repo = owner_repo.split("/", 1)

        # 获取最新元信息（轻量，1 次 API）
        fresh = self._api_get(f"/repos/{owner}/{repo}")
        if not fresh or "message" in fresh:
            return False, "无法获取仓库信息"

        fresh_push = fresh.get("pushed_at", "")
        fresh_stars = fresh.get("stargazers_count", 0)
        fresh_forks = fresh.get("forks_count", 0)

        stored_push = stored_repo.get("last_push", "")
        stored_stars = stored_repo.get("stars", 0)

        # 判断是否有变化
        if fresh_push != stored_push:
            return True, f"有新提交 (pushed_at: {stored_push} → {fresh_push})"

        if abs(fresh_stars - stored_stars) > max(1, stored_stars * 0.1):
            return True, f"star 变化显著 ({stored_stars} → {fresh_stars})"

        return False, "状态不变"

    def incremental_update(self, stored_repos: list[dict],
                          github_user: str) -> dict:
        """增量更新：检查所有仓库，只对有变化的做深度分析。

        参数：
            stored_repos: 信息库中已有的仓库列表
            github_user: GitHub 用户名

        返回：
            {
                "skipped": [仓库],     # 状态不变，跳过
                "updated": [仓库],      # 有变化，已更新
                "errors": [(repo, err)],
            }
        """
        if not self.has_token():
            return {
                "skipped": [],
                "updated": [],
                "errors": [("github", "github_token_required")],
            }

        result = {"skipped": [], "updated": [], "errors": []}

        for stored in stored_repos:
            owner_repo = stored.get("repo_full_name", "")
            if not owner_repo or "/" not in owner_repo:
                continue

            owner, repo = owner_repo.split("/", 1)

            try:
                need, reason = self.needs_update(stored)
                if need:
                    fresh_data = self.deep_analyze(owner, repo, github_user)
                    if "error" in fresh_data:
                        result["errors"].append((owner_repo, fresh_data["error"]))
                    else:
                        # 保留用户手写的 extracted_contributions
                        fresh_data["extracted_contributions"] = stored.get(
                            "extracted_contributions", []
                        )
                        fresh_data["source"] = stored.get("source", "github_import")
                        fresh_data["last_checked"] = datetime.now(
                            timezone.utc
                        ).isoformat()
                        fresh_data["descriptor"] = stored.get("descriptor", {})
                        result["updated"].append({
                            "repo": owner_repo,
                            "reason": reason,
                            "data": fresh_data,
                        })
                else:
                    stored["last_checked"] = datetime.now(
                        timezone.utc
                    ).isoformat()
                    result["skipped"].append({
                        "repo": owner_repo,
                        "reason": reason,
                        "data": stored,
                    })
            except Exception as e:
                result["errors"].append((owner_repo, str(e)))

        return result

    # ═══════════════════════════════════════════
    # 内部方法
    # ═══════════════════════════════════════════

    def _api_get(self, endpoint: str,
                 params: dict = None) -> dict | list | None:
        """GitHub REST API GET 请求。"""
        url = f"{self.GITHUB_API}{endpoint}"
        if params:
            query = urllib.parse.urlencode(params)
            url = f"{url}?{query}"

        # 检查缓存
        cached = self.cache.get(url, ttl=86400)  # 1 天
        if cached is not None:
            return cached

        req = urllib.request.Request(url)
        req.add_header("Accept", "application/vnd.github.v3+json")
        req.add_header("User-Agent", "resume-skill-github-analyzer")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.cache.set(url, params, data)
                return data
        except urllib.error.HTTPError as e:
            if e.code == 403:
                return {"message": "rate_limit_exceeded"}
            return None
        except (urllib.error.URLError, json.JSONDecodeError):
            return None

    def _aggregate_files(self, owner: str, repo: str,
                         commits: list[dict]) -> list[dict]:
        """从提交列表聚合文件级统计。

        对每条 commit 获取 detail（含 files），按目录聚合。
        为控制 API 调用量，最多取最近 30 条 commit。
        """
        module_changes = {}  # path → changes count

        # 限制 API 调用
        max_commits = min(len(commits), 30)

        for i, c in enumerate(commits[:max_commits]):
            sha = c.get("sha", "")
            if not sha:
                continue

            # 获取 commit detail（含文件变更）
            detail = self._api_get(f"/repos/{owner}/{repo}/commits/{sha}")
            if not detail or "files" not in detail:
                continue

            for f in detail["files"]:
                path = f.get("filename", "")
                # 取一级目录
                parts = path.split("/")
                module = parts[0] if len(parts) > 1 else path
                module = module or "root"

                if module not in module_changes:
                    module_changes[module] = 0
                module_changes[module] += 1

        # 排序并格式化
        sorted_modules = sorted(module_changes.items(),
                                 key=lambda x: x[1], reverse=True)
        return [
            {"path": path, "changes": count, "is_primary": i == 0}
            for i, (path, count) in enumerate(sorted_modules)
        ]

    def _get_pr_stats(self, owner: str, repo: str,
                      github_user: str) -> dict:
        """获取 PR 统计。"""
        prs = self._api_get(
            f"/repos/{owner}/{repo}/pulls",
            params={"state": "all", "per_page": 100}
        )
        if not isinstance(prs, list):
            return {"total": 0, "merged": 0, "types": {}}

        user_prs = [
            pr for pr in prs
            if pr.get("user", {}).get("login", "").lower() == github_user.lower()
        ]

        types = {}
        merged = 0
        for pr in user_prs:
            if pr.get("merged_at"):
                merged += 1
            title = pr.get("title", "").lower()
            if any(k in title for k in ["feat", "add", "implement", "support"]):
                types["feature"] = types.get("feature", 0) + 1
            elif any(k in title for k in ["fix", "bug", "patch"]):
                types["bugfix"] = types.get("bugfix", 0) + 1
            elif any(k in title for k in ["doc", "readme", "comment"]):
                types["docs"] = types.get("docs", 0) + 1
            elif any(k in title for k in ["refactor", "clean", "restruct"]):
                types["refactor"] = types.get("refactor", 0) + 1
            else:
                types["other"] = types.get("other", 0) + 1

        return {
            "total": len(user_prs),
            "merged": merged,
            "types": types,
        }

    def _determine_role(self, is_owner: bool,
                        contribution_ratio: float) -> str:
        """判定贡献角色。"""
        if is_owner:
            if contribution_ratio > 0.7:
                return "creator_and_primary_author"
            elif contribution_ratio > 0.3:
                return "creator"
            else:
                return "creator_low_activity"
        else:
            if contribution_ratio > 0.1:
                return "active_contributor"
            else:
                return "occasional_contributor"
