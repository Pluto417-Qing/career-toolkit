#!/usr/bin/env python
"""简历生成命令行工具。

整合所有模块提供完整的 CLI 接口。
"""

import argparse
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import yaml

# 添加模块路径
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from profile.profile_manager import ProfileManager, create_profile_from_resume
from profile.resume_importer import ResumeImporter
from jd.jd_analyzer import JDAnalyzer
from ranker.experience_ranker import ExperienceRanker
from condenser.content_condenser import ContentCondenser
from condenser.expression_optimizer import ExpressionOptimizer
from condenser.highlighter import Highlighter
from question.question_generator import QuestionGenerator
from pipeline.orchestrator import ResumeOrchestrator
from pipeline.template_system import TemplateManager
from analyzers.github_analyzer import GitHubAnalyzer
from analyzers.paper_analyzer import PaperAnalyzer
from freshness.freshness_checker import FreshnessChecker
from timeline.parser import extract_timeline_events, detect_gaps
from timeline.renderer_html import render_html

# 向后兼容别名
ResumeBuilder = ResumeOrchestrator


def main():
    """主入口。"""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # 根据命令分发
    if args.command == "build":
        cmd_build(args)
    elif args.command == "update":
        cmd_update(args)
    elif args.command == "import":
        cmd_import(args)
    elif args.command == "analyze-jd":
        cmd_analyze_jd(args)
    elif args.command == "profile":
        cmd_profile(args)
    elif args.command == "optimize":
        cmd_optimize(args)
    elif args.command == "templates":
        cmd_templates(args)
    elif args.command == "compare":
        cmd_compare(args)
    elif args.command == "github":
        cmd_github(args)
    elif args.command == "paper":
        cmd_paper(args)
    elif args.command == "timeline":
        cmd_timeline(args)
    elif args.command == "check-fresh":
        cmd_check_fresh(args)


def create_parser():
    """创建命令行解析器。"""
    parser = argparse.ArgumentParser(
        prog="resume",
        description="简历生成工具 - 信息库驱动的智能简历构建系统",
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # ═══════════════════════════════════════════
    # update 命令：阶段一 - 个人信息更新
    # ═══════════════════════════════════════════
    update_parser = subparsers.add_parser("update", help="更新个人信息库")
    update_parser.add_argument("user_id", help="用户 ID")
    update_parser.add_argument("--github-user", help="GitHub 用户名（用于仓库分析）")
    update_parser.add_argument("--freshness-days", type=int, default=30,
                               help="新鲜度阈值天数（默认 30）")
    update_parser.add_argument("--skip-freshness", action="store_true",
                              help="跳过新鲜度检查")

    # ═══════════════════════════════════════════
    # import 命令：从已有简历导入信息库
    # ═══════════════════════════════════════════
    import_parser = subparsers.add_parser("import",
                                          help="从已有简历 YAML 导入信息库")
    import_parser.add_argument("user_id", help="用户 ID")
    import_parser.add_argument("--from-resume", required=True,
                              help="已有简历 YAML 路径")
    import_parser.add_argument("--interactive", action="store_true",
                              help="导入后交互追问空字段")

    # ═══════════════════════════════════════════
    # build 命令：构建简历
    # ═══════════════════════════════════════════
    build_parser = subparsers.add_parser("build", help="构建简历")
    build_parser.add_argument("user_id", help="用户 ID")
    build_parser.add_argument("--jd", help="JD 文件路径或文本（省略则生成通用版）")
    build_parser.add_argument("--out-dir", default="output", help="输出目录")
    build_parser.add_argument("--theme", default="modern",
                              help="主题（classic/modern/minimal/compact/elegant/academic/infographic/creative/executive/metro/tech）")
    build_parser.add_argument("--format", default="html",
                              choices=["html", "markdown", "json"],
                              help="输出格式")
    build_parser.add_argument("--pdf", action="store_true",
                             help="同时生成 PDF（调用 resume-builder 的一页纸兜底）")
    build_parser.add_argument("--interactive", action="store_true",
                              help="交互模式")
    build_parser.add_argument("--verbose", action="store_true",
                              help="详细输出")

    # ═══════════════════════════════════════════
    # analyze-jd 命令：分析 JD
    # ═══════════════════════════════════════════
    jd_parser = subparsers.add_parser("analyze-jd", help="分析 JD")
    jd_parser.add_argument("jd_file", help="JD 文件路径")
    jd_parser.add_argument("--out", help="输出文件路径")

    # ═══════════════════════════════════════════
    # profile 命令：信息库管理
    # ═══════════════════════════════════════════
    profile_parser = subparsers.add_parser("profile", help="信息库管理")
    profile_parser.add_argument("action",
                                choices=["list", "show", "create", "migrate", "delete"],
                                help="操作类型")
    profile_parser.add_argument("--user-id", help="用户 ID")
    profile_parser.add_argument("--resume", help="旧版简历文件路径（用于迁移）")
    profile_parser.add_argument("--confirm", action="store_true",
                                help="确认删除")

    # ═══════════════════════════════════════════
    # optimize 命令：优化文本
    # ═══════════════════════════════════════════
    opt_parser = subparsers.add_parser("optimize", help="优化文本")
    opt_parser.add_argument("text", help="要优化的文本")
    opt_parser.add_argument("--mode", default="standard",
                            choices=["standard", "aggressive", "conservative"],
                            help="优化模式")

    # ═══════════════════════════════════════════
    # templates 命令：列出模板
    # ═══════════════════════════════════════════
    subparsers.add_parser("templates", help="列出所有模板")

    # ═══════════════════════════════════════════
    # compare 命令：对比模板
    # ═══════════════════════════════════════════
    compare_parser = subparsers.add_parser("compare", help="对比模板")
    compare_parser.add_argument("user_id", help="用户 ID")
    compare_parser.add_argument("--jd", required=True, help="JD 文件路径")
    compare_parser.add_argument("--out", help="对比报告输出路径")

    # ═══════════════════════════════════════════
    # github 命令：GitHub 仓库分析
    # ═══════════════════════════════════════════
    github_parser = subparsers.add_parser("github", help="GitHub 仓库分析")
    github_sub = github_parser.add_subparsers(dest="github_action", help="GitHub 操作")

    g_search = github_sub.add_parser("search", help="搜索并过滤用户仓库")
    g_search.add_argument("--user-id", required=True, help="信息库用户 ID")
    g_search.add_argument("--github-user", required=True, help="GitHub 用户名")
    g_search.add_argument("--include-forks", action="store_true", help="包含 fork 仓库")

    g_analyze = github_sub.add_parser("analyze", help="深度分析单个仓库")
    g_analyze.add_argument("--user-id", required=True, help="信息库用户 ID")
    g_analyze.add_argument("--github-user", required=True, help="GitHub 用户名")
    g_analyze.add_argument("--repo", required=True, help="owner/repo 格式的仓库名")

    g_update = github_sub.add_parser("update", help="增量更新已存储的仓库")
    g_update.add_argument("--user-id", required=True, help="信息库用户 ID")
    g_update.add_argument("--github-user", required=True, help="GitHub 用户名")

    # ═══════════════════════════════════════════
    # paper 命令：论文分析
    # ═══════════════════════════════════════════
    paper_parser = subparsers.add_parser("paper", help="论文分析")
    paper_sub = paper_parser.add_subparsers(dest="paper_action", help="论文操作")

    p_analyze = paper_sub.add_parser("analyze", help="从 URL 分析论文")
    p_analyze.add_argument("--user-id", required=True, help="信息库用户 ID")
    p_analyze.add_argument("--url", required=True, help="论文 URL（DOI / ArXiv / 其他）")
    p_analyze.add_argument("--non-interactive", action="store_true",
                           help="非交互模式（不询问个人贡献）")

    # ═══════════════════════════════════════════
    # timeline 命令：时间轴可视化
    # ═══════════════════════════════════════════
    timeline_parser = subparsers.add_parser("timeline", help="生成知识库时间轴")
    timeline_parser.add_argument("--user-id", required=True, help="信息库用户 ID")
    timeline_parser.add_argument("--out", default="timeline.html",
                                help="HTML 输出路径（默认 timeline.html）")
    timeline_parser.add_argument("--min-gap", type=int, default=3,
                                help="最小空白期月数（默认 3）")

    # ═══════════════════════════════════════════
    # check-fresh 命令：新鲜度检查
    # ═══════════════════════════════════════════
    fresh_parser = subparsers.add_parser("check-fresh", help="检查外部数据新鲜度")
    fresh_parser.add_argument("--user-id", required=True, help="信息库用户 ID")
    fresh_parser.add_argument("--days", type=int, default=30,
                             help="过期阈值天数（默认 30）")

    return parser


# ═══════════════════════════════════════════════════════════
# 命令实现
# ═══════════════════════════════════════════════════════════

def cmd_update(args):
    """阶段一：个人信息更新。"""
    manager = ProfileManager()
    profile = manager.load_profile(args.user_id)

    if not profile:
        print(f"📝 首次建库：{args.user_id}")
        _interactive_first_setup(manager, args)
        return

    # 已有信息库 → 更新流程
    print(f"👤 用户：{profile.get('basics', {}).get('name', args.user_id)}")
    updated_at = profile.get("meta", {}).get("updated_at", "未知")
    print(f"   上次更新：{updated_at}")

    # Step 1: 新鲜度检查
    if not args.skip_freshness:
        stale = manager.check_freshness(args.user_id, args.freshness_days)
        if stale:
            print(f"\n📊 检测到 {len(stale)} 个可能过期的条目：")
            for s in stale:
                days_str = f"{s['days_since_check']} 天前" if s["days_since_check"] >= 0 else "从未检查"
                print(f"   - [{s['type']}] {s['name']} ({days_str})")
            print("\n   是否刷新外部数据？[全部刷新 / 逐个选择 / 跳过]")
            choice = input("   > ").strip().lower()
            if choice in ("全部刷新", "all", "a"):
                github_user = _get_github_user(args, profile)
                if github_user:
                    if not _require_github_token():
                        print("   ⏭️  跳过 GitHub 刷新")
                    else:
                        print(f"\n   🔄 增量更新 GitHub 仓库...")
                        gh = GitHubAnalyzer()
                        res = gh.incremental_update(
                            profile.get("github_repos", []), github_user)
                        print(f"   ✅ 更新 {len(res['updated'])} 个，"
                              f"跳过 {len(res['skipped'])} 个，"
                              f"失败 {len(res['errors'])} 个")
                        if res["updated"]:
                            # 合并跳过的和更新的（都含 data 字段）
                            all_repos = [s["data"] for s in res["skipped"]]
                            all_repos += [u["data"] for u in res["updated"]]
                            manager.update_profile(args.user_id,
                                                 {"github_repos": all_repos})
            elif choice in ("逐个选择", "select", "s"):
                print("   ℹ️  请使用 'resume github update' 或"
                      "'resume paper analyze' 逐个更新")
            else:
                print("   ⏭️  跳过新鲜度刷新")
        else:
            print("\n✅ 所有外部数据在新鲜期内")

    # Step 2: 询问新增内容
    print("\n📋 自上次更新以来，有新的经历要添加吗？")
    print("   [1] 新的工作/实习")
    print("   [2] 新的 GitHub 仓库")
    print("   [3] 新的论文")
    print("   [4] 新的奖项/证书")
    print("   [5] 没有新增")
    additions = input("   选择（逗号分隔）> ").strip()

    if "1" in additions:
        _add_work_entry_interactive(manager, args.user_id)
    if "2" in additions:
        github_user = _get_github_user(args, profile)
        if github_user:
            if _require_github_token():
                print(f"\n   🔍 搜索 GitHub 用户：{github_user}")
                gh = GitHubAnalyzer()
                repos = gh.search_repos(github_user)
                worth = [r for r in repos if r.get("_filter_flag") == "worth_analyzing"]
                if worth:
                    print(f"   找到 {len(worth)} 个值得分析的仓库：")
                    for i, r in enumerate(worth):
                        print(f"   [{i+1}] {r['full_name']} (⭐{r['stars']})")
                    print("   请用 'resume github analyze --user-id "
                          f"{args.user_id} --github-user {github_user} "
                          "--repo owner/repo' 深度分析")
                else:
                    print("   未找到值得分析的仓库")
    if "3" in additions:
        print("\n   📄 论文解析")
        url = input("   论文 URL？(DOI / ArXiv / 其他) ").strip()
        if url:
            print(f"   请用 'resume paper analyze --user-id "
                  f"{args.user_id} --url {url}' 分析")
    if "4" in additions:
        _add_award_entry_interactive(manager, args.user_id)

    # Step 3: 检查待确认条目
    pending = _check_pending_entries(profile)
    if pending:
        print(f'\n⚠️  以下 {len(pending)} 个条目上次标记为"需补充"：')
        for p in pending:
            print(f"   - [{p['type']}] {p['name']}: {p['missing']}")
        print("   是否现在补充？[y/n]")
        if input("   > ").strip().lower() in ("y", "yes"):
            _resolve_pending_entries(manager, args.user_id, profile, pending)

    # Step 4: 确认保存
    print("\n✅ 信息库已更新")
    # 更新 last_sync_check
    import time
    profile = manager.load_profile(args.user_id)
    if profile:
        profile.setdefault("meta", {})["last_sync_check"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        manager.update_profile(args.user_id, {"meta": profile["meta"]})


def _interactive_first_setup(manager: ProfileManager, args):
    """首次建库的交互流程。"""
    print("\n" + "=" * 60)
    print("  首次建库流程")
    print("=" * 60)

    # 基础信息
    print("\n── 基础信息 ──")
    name = input("姓名？ ").strip()
    label = input("当前职位/求职方向？ ").strip()
    phone = input("手机？（可跳过）").strip() or ""
    email = input("邮箱？（可跳过）").strip() or ""
    github_user = args.github_user or input("GitHub 用户名？（可跳过）").strip() or ""

    profiles = []
    if github_user:
        profiles.append({"network": "GitHub", "username": github_user,
                        "url": f"https://github.com/{github_user}"})

    basics = {
        "name": name, "label": label, "phone": phone,
        "email": email, "profiles": profiles,
    }

    # 教育背景
    education = []
    print("\n── 教育背景 ──")
    while True:
        edu = _input_education()
        if edu:
            education.append(edu)
        if input("还有其他教育经历吗？[y/n] ").strip().lower() not in ("y", "yes"):
            break

    # 工作经历
    work = []
    print("\n── 工作/实习经历 ──")
    while True:
        entry = _input_work()
        if entry:
            work.append(entry)
        if input("还有其他工作/实习经历吗？[y/n] ").strip().lower() not in ("y", "yes"):
            break

    # 技能
    skills = []
    print("\n── 技能 ──")
    print("技能分组录入（格式：组名: 关键词1, 关键词2, ...）")
    while True:
        line = input("> ").strip()
        if not line:
            break
        if ":" in line:
            group_name, keywords = line.split(":", 1)
            skills.append({
                "name": group_name.strip(),
                "keywords": [k.strip() for k in keywords.split(",")],
            })

    # 奖项
    awards = []
    print("\n── 奖项/证书 ──")
    while True:
        line = input("> ").strip()
        if not line:
            break
        awards.append({"title": line})

    # 构建 Profile
    profile_data = {
        "basics": basics,
        "education": education,
        "work": work,
        "skills": skills,
        "awards": awards,
    }

    if github_user:
        print(f"\n📦 GitHub 用户名: {github_user}")
        print("   可用 'resume github search --user-id "
              f"{args.user_id} --github-user {github_user}' 分析仓库")

    print(f"\n📋 信息库汇总：")
    print(f"   - 基础信息: {name}, {label}")
    print(f"   - 教育: {len(education)} 段")
    print(f"   - 工作: {len(work)} 段")
    print(f"   - 技能: {len(skills)} 组")
    print(f"   - 奖项: {len(awards)} 项")

    confirm = input("\n确认保存？[y/n] ").strip().lower()
    if confirm in ("y", "yes"):
        manager.create_profile(args.user_id, profile_data)
        print(f"✅ 信息库已保存: profiles/{args.user_id}/profile.yaml")
    else:
        print("❌ 已取消")


def _input_education() -> dict:
    """交互式输入教育背景。"""
    institution = input("学校？ ").strip()
    if not institution:
        return {}
    degree = input("学位？ ").strip()
    area = input("专业？ ").strip()
    start = input("开始时间？(YYYY.MM) ").strip()
    end = input("结束时间？(YYYY.MM 或 至今) ").strip()
    gpa = input("GPA？（可跳过）").strip() or ""

    return {
        "institution": institution,
        "degree": degree,
        "area": area,
        "start": start,
        "end": end,
        "gpa": gpa,
    }


def _input_work() -> dict:
    """交互式输入工作经历。"""
    org = input("公司？ ").strip()
    if not org:
        return {}
    position = input("职位？ ").strip()
    department = input("部门？（可跳过）").strip() or ""
    start = input("开始时间？(YYYY.MM) ").strip()
    end = input("结束时间？(YYYY.MM 或 至今) ").strip()
    tech = input("技术栈？（逗号分隔，可跳过）").strip()
    tech_list = [t.strip() for t in tech.split(",")] if tech else []

    # 项目背景
    print("── 项目背景（项目做了什么）──")
    proj_name = input("项目名称？ ").strip()
    proj_desc = input("项目是做什么的？ ").strip()
    proj_scale = input("项目规模/团队大小？ ").strip()

    # 个人贡献
    print("── 个人贡献（你做了什么，逐条输入，空行结束）──")
    contributions = []
    while True:
        line = input("> ").strip()
        if not line:
            break
        contributions.append({"action": "完成", "target": line})

    importance = input("这段经历重要性？(1-10) ").strip()
    try:
        rating = int(importance)
    except ValueError:
        rating = 5

    return {
        "organization": org,
        "position": position,
        "department": department,
        "start": start,
        "end": end,
        "tech": tech_list,
        "project_context": {
            "name": proj_name,
            "description": proj_desc,
            "scale": proj_scale,
        },
        "personal_contribution": contributions,
        "descriptor": {"user_importance_rating": rating},
    }


def _add_work_entry_interactive(manager: ProfileManager, user_id: str):
    """交互式添加工作条目。"""
    print("\n── 新增工作/实习经历 ──")
    entry = _input_work()
    if entry:
        manager.add_entry(user_id, "work", entry)
        print("✅ 已添加")


def _add_award_entry_interactive(manager: ProfileManager, user_id: str):
    """交互式添加奖项条目。"""
    print("\n── 新增奖项/证书 ──")
    title = input("奖项/证书名称？ ").strip()
    if title:
        award = {"title": title}
        date = input("获得时间？(可跳过) ").strip()
        if date:
            award["date"] = date
        awarder = input("颁发机构？(可跳过) ").strip()
        if awarder:
            award["awarder"] = awarder
        manager.add_entry(user_id, "award", award)
        print("✅ 已添加")


def _check_pending_entries(profile: dict) -> list[dict]:
    """检查标记为需补充的条目。"""
    pending = []
    for section in ["work", "projects", "education", "github_repos", "publications"]:
        for entry in profile.get(section, []):
            desc = entry.get("descriptor", {})
            if desc.get("need_supplement"):
                missing = desc.get("missing_fields", "需补充信息")
                name = (entry.get("organization") or entry.get("name")
                        or entry.get("title") or entry.get("repo_full_name", ""))
                pending.append({
                    "type": section,
                    "id": entry.get("id", ""),
                    "name": name,
                    "missing": missing,
                })
    return pending


def _resolve_pending_entries(manager: ProfileManager, user_id: str,
                              profile: dict, pending: list[dict]):
    """逐个交互解决待补充条目。

    对每个 need_supplement 条目，根据缺失字段结构化追问：
    - project_context：项目做了什么 + 规模
    - personal_contribution：你做了什么（多条，每条含 action/result）
    若 missing 为非结构化字符串则回退为简单文本输入。
    """
    for p in pending:
        section = p.get("section") or p.get("type", "")
        entry_name = p.get("name", "")
        missing_fields = p.get("missing", [])
        entry_id = p.get("id", "")

        # 归一化为列表
        if isinstance(missing_fields, str):
            missing_fields = [missing_fields]

        print(f"\n   ── [{section}] {entry_name} ──")

        updates = {}
        need_project = any("project_context" in m for m in missing_fields)
        need_contrib = any("personal_contribution" in m for m in missing_fields)

        # 无特定匹配时回退为简单输入
        if not need_project and not need_contrib:
            print(f"   待补充：{', '.join(missing_fields)}")
            answer = input("   请输入补充内容（输入 s 跳过）: ").strip()
            if answer.lower() != "s" and answer:
                manager.update_entry(user_id, section, entry_id, {
                    "descriptor": {
                        "need_supplement": False,
                        "supplemented_value": answer,
                    }
                })
                print("   ✅ 已更新")
            continue

        # 追问项目背景
        if need_project:
            print(f"   📋 项目背景（项目做了什么）")
            desc = input("   项目描述（简述目标和业务价值，输入 s 跳过）: ").strip()
            if desc.lower() == "s" or not desc:
                desc = ""
            scale = input("   项目规模（如日活500万+、服务100万用户）: ").strip()
            if scale.lower() == "s":
                scale = ""
            if desc or scale:
                updates["project_context"] = {
                    "name": entry_name,
                    "description": desc,
                    "scale": scale,
                }

        # 追问个人贡献
        if need_contrib:
            print(f"   👤 个人贡献（你做了什么）")
            print(f"   逐条输入，每条一个贡献，空行结束：")
            contributions = []
            while True:
                line = input(f"   贡献 {len(contributions)+1}: ").strip()
                if not line or line.lower() == "s":
                    break
                contributions.append({
                    "id": f"contrib_{uuid.uuid4().hex[:6]}",
                    "text": line,
                })
            if contributions:
                updates["personal_contribution"] = contributions

        # 标记已补充
        updates.setdefault("descriptor", {})
        updates["descriptor"]["need_supplement"] = False

        if updates.get("project_context") or updates.get("personal_contribution"):
            manager.update_entry(user_id, section, entry_id, updates)
            print("   ✅ 已更新")


def cmd_import(args):
    """从已有简历 YAML 导入信息库（只提取硬性信息）。"""
    resume_path = Path(args.from_resume)
    if not resume_path.exists():
        print(f"❌ 简历文件不存在：{resume_path}")
        return

    print(f"📥 导入简历：{resume_path}")
    print(f"   用户 ID: {args.user_id}")

    importer = ResumeImporter()
    result = importer.import_resume(str(resume_path))

    profile = result["profile"]
    extracted = result["extracted"]
    stripped = result["stripped"]
    missing = result["missing"]

    # 保存信息库
    manager = ProfileManager()
    # 如果已存在则先删除
    if manager.load_profile(args.user_id):
        manager.delete_profile(args.user_id, confirm=True)
    manager.create_profile(args.user_id, profile)
    print(f"\n✅ 信息库已创建：profiles/{args.user_id}/profile.yaml")

    # 显示提取统计
    print(f"\n📊 提取统计：")
    print(f"   教育：{extracted['education_count']} 条")
    print(f"   工作：{extracted['work_count']} 条")
    print(f"   项目：{extracted['project_count']} 条")
    print(f"   技能：{extracted['skill_count']} 条")
    print(f"   奖项：{extracted['award_count']} 条")

    # 显示删去的描述性内容
    if stripped.get("basics"):
        print(f"\n🗑️  删去的描述性内容：")
        print(f"   basics: {', '.join(stripped['basics'].keys())}"
              f"（summary/自我评价等）")
    if stripped.get("highlights_removed"):
        print(f"   highlights: {stripped['highlights_removed']} 条"
              f"（描述性亮点，将在交互中重新采集）")

    # 显示缺失字段
    if missing:
        print(f"\n⚠️  需要补充的字段（{len(missing)} 个条目）：")
        for m in missing:
            print(f"   [{m['section']}] {m['name']}")
            print(f"      缺失：{', '.join(m['missing'])}")

        if args.interactive:
            _resolve_pending_entries(manager, args.user_id, profile, missing)
        else:
            print(f"\n💡 提示：用 'resume import {args.user_id}"
                  f" --from-resume ... --interactive' 交互追问")
    else:
        print(f"\n✅ 所有必要字段已提取完整")


def cmd_build(args):
    """构建简历（有 JD → JD 适配版，无 JD → 通用版）。"""
    mode = "JD 适配版" if args.jd else "通用版"
    print(f"🔨 构建简历（{mode}）...")
    print(f"   用户 ID: {args.user_id}")
    print(f"   主题: {args.theme}")

    # 初始化构建器
    builder = ResumeBuilder()

    # 加载 JD（可选）
    jd_text = None
    if args.jd:
        jd_text = load_jd(args.jd)
        if not jd_text:
            print("❌ 无法加载 JD")
            return

    # 构建简历
    result = builder.build_resume(args.user_id, jd_text)

    if result["status"] != "success":
        print(f"❌ 构建失败：{result.get('errors', [])}")
        return

    # 输出详细信息
    if args.verbose:
        print("\n📊 构建详情：")
        for step in result["steps"]:
            status = "✅" if step["status"] == "success" else "❌"
            print(f"   {status} {step['step']}")
            if step.get("error"):
                print(f"      ⚠️  {step['error']}")
            if step.get("data"):
                for key, value in step["data"].items():
                    print(f"      - {key}: {value}")

    # 保存 resume.yaml（给 render.py 消费）
    output_dir = Path(args.out_dir) / args.user_id
    output_dir.mkdir(parents=True, exist_ok=True)
    resume_yaml_path = output_dir / "resume.yaml"

    # 剥离内部元数据（line_count/estimated_pages 等），只保留渲染需要的数据
    render_data = {k: v for k, v in result["resume"].items()
                   if k not in ("line_count", "word_count",
                               "estimated_pages", "fits_one_page")}
    with open(resume_yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(render_data, f, allow_unicode=True,
                 sort_keys=False, default_flow_style=False)
    print(f"\n💾 resume.yaml 已保存：{resume_yaml_path}")

    # 渲染
    if args.pdf:
        # 调用 resume-builder 的 render.py（含一页纸兜底）
        render_py = (Path(__file__).resolve().parent.parent.parent
                     / "resume-builder" / "scripts" / "render.py")
        cmd = [sys.executable, str(render_py), str(resume_yaml_path),
               "--theme", args.theme, "--out-dir", str(output_dir), "--pdf"]
        print(f"📄 调用 render.py 生成 PDF...")
        subprocess.run(cmd, check=True)
        print(f"✅ PDF 已生成：{output_dir / 'resume.pdf'}")
    else:
        # 用 TemplateManager 渲染 HTML/Markdown/JSON
        template_manager = TemplateManager()
        template = template_manager.get_template(args.theme)
        if not template:
            print(f"❌ 主题不存在：{args.theme}")
            print(f"   可用主题：{', '.join(t['name'] for t in template_manager.list_templates())}")
            return

        output = template.render(render_data, args.format)
        ext = {"html": "html", "markdown": "md", "json": "json"}[args.format]
        out_file = output_dir / f"resume.{ext}"
        out_file.write_text(output, encoding="utf-8")
        print(f"✅ 简历已生成：{out_file}")

    # 显示问题
    if result["questions"]:
        print(f"\n❓ 需要确认的问题：{result['questions']['total_count']} 个")
        print(f"   高优先级：{result['questions']['high_priority_count']}")

        if args.interactive:
            handle_interactive_questions(builder, args.user_id, result["questions"])


def cmd_analyze_jd(args):
    """分析 JD。"""
    print(f"🔍 分析 JD...")

    jd_text = Path(args.jd_file).read_text(encoding="utf-8")

    analyzer = JDAnalyzer()
    result = analyzer.analyze(jd_text)

    print(f"\n📊 分析结果：")
    print(f"   质量评分：{result['quality_score']}")
    print(f"   必备关键词：{len(result['keywords']['required'])} 个")
    print(f"   加分关键词：{len(result['keywords']['preferred'])} 个")
    print(f"   概念映射：{len(result['concept_mapping'])} 个")

    print(f"\n🔴 必备关键词：")
    for kw in result["keywords"]["required"][:10]:
        print(f"   - {kw['keyword']} (权重 {kw['weight']})")

    print(f"\n🧩 概念映射：")
    for concept in result["concept_mapping"]:
        print(f"   - {concept['concept']}: {concept.get('matched_keywords', [])}")

    if args.out:
        analyzer.save_analysis(result, args.out)
        print(f"\n💾 分析结果已保存：{args.out}")


def cmd_profile(args):
    """信息库管理。"""
    manager = ProfileManager()

    if args.action == "list":
        users = manager.list_users()
        print(f"📋 用户列表 ({len(users)} 个)：")
        for user in users:
            profile = manager.load_profile(user)
            if profile:
                name = profile.get("basics", {}).get("name", user)
                print(f"   - {user}: {name}")

    elif args.action == "show":
        if not args.user_id:
            print("❌ 请指定 --user-id")
            return

        profile = manager.load_profile(args.user_id)
        if not profile:
            print(f"❌ 用户不存在：{args.user_id}")
            return

        basics = profile.get("basics", {})
        print(f"👤 用户信息：")
        print(f"   姓名：{basics.get('name', '')}")
        print(f"   标签：{basics.get('label', '')}")
        print(f"   邮箱：{basics.get('email', '')}")
        print(f"   教育背景：{len(profile.get('education', []))} 条")
        print(f"   工作经历：{len(profile.get('work', []))} 条")
        print(f"   项目经历：{len(profile.get('projects', []))} 条")

    elif args.action == "create":
        if not args.user_id:
            print("❌ 请指定 --user-id")
            return

        print(f"📝 创建信息库：{args.user_id}")
        print("   请交互式输入信息（待实现）")

    elif args.action == "migrate":
        if not args.user_id or not args.resume:
            print("❌ 请指定 --user-id 和 --resume")
            return

        print(f"📦 迁移旧版简历：{args.resume}")
        profile = create_profile_from_resume(args.resume)
        manager.create_profile(args.user_id, profile)
        print(f"✅ 迁移成功：{args.user_id}")

    elif args.action == "delete":
        if not args.user_id:
            print("❌ 请指定 --user-id")
            return

        if not args.confirm:
            print("⚠️ 删除操作需要 --confirm 确认")
            return

        success = manager.delete_profile(args.user_id, confirm=True)
        if success:
            print(f"✅ 已删除：{args.user_id}")
        else:
            print(f"❌ 删除失败")


def cmd_optimize(args):
    """优化文本。"""
    optimizer = ExpressionOptimizer()
    optimized = optimizer.optimize_text(args.text, mode=args.mode)

    print(f"📝 原文：{args.text}")
    print(f"✨ 优化后：{optimized}")

    suggestions = optimizer.suggest_improvements(args.text)
    if suggestions:
        print(f"\n💡 改进建议：")
        for s in suggestions[:5]:
            print(f"   - [{s['priority']}] {s['issue']}")
            print(f"     {s['suggestion']}")


def cmd_templates(args):
    """列出模板。"""
    manager = TemplateManager()
    templates = manager.list_templates()

    print("📋 可用模板：")
    for t in templates:
        print(f"\n   {t['name']}: {t['display_name']}")
        print(f"   {t['description']}")


def cmd_compare(args):
    """对比模板。"""
    print(f"🔄 对比模板...")

    builder = ResumeBuilder()

    jd_text = load_jd(args.jd)
    if not jd_text:
        print("❌ 无法加载 JD")
        return

    result = builder.build_resume(args.user_id, jd_text)
    if result["status"] != "success":
        print(f"❌ 构建失败：{result.get('errors', [])}")
        return

    template_manager = TemplateManager()
    comparison = template_manager.compare_templates(result["resume"])

    print(f"\n📊 模板对比：")
    for t in comparison["templates"]:
        print(f"   - {t['display_name']}: HTML 长度 {t['html_length']} 字符")

    print(f"\n💡 推荐：")
    for rec in comparison["recommendations"]:
        print(f"   - {rec['template']}: {rec['reason']}")

    if args.out:
        Path(args.out).write_text(json.dumps(comparison, ensure_ascii=False, indent=2),
                                  encoding="utf-8")
        print(f"\n💾 对比报告已保存：{args.out}")


# ═══════════════════════════════════════════════════════════
# GitHub 仓库分析命令
# ═══════════════════════════════════════════════════════════

def cmd_github(args):
    """GitHub 仓库分析。"""
    if not args.github_action:
        print("❌ 请指定子命令：search / analyze / update")
        return

    if args.github_action == "search":
        _github_search(args)
    elif args.github_action == "analyze":
        _github_analyze(args)
    elif args.github_action == "update":
        _github_update(args)


def _github_search(args):
    """搜索并过滤用户仓库。"""
    print(f"🔍 搜索 GitHub 用户：{args.github_user}")

    if not _require_github_token():
        return

    analyzer = GitHubAnalyzer()
    repos = analyzer.search_repos(args.github_user, args.include_forks)

    if not repos:
        print("❌ 未找到仓库，或 GitHub API 调用失败")
        return

    # 按过滤标记分组
    worth = [r for r in repos if r["_filter_flag"] == "worth_analyzing"]
    low = [r for r in repos if r["_filter_flag"] == "low_activity"]
    dead = [r for r in repos if r["_filter_flag"] == "skip_dead"]

    print(f"\n📊 共找到 {len(repos)} 个仓库：")
    print(f"   ✅ 值得分析：{len(worth)} 个")
    print(f"   ⚠️  低活跃度：{len(low)} 个")
    print(f"   ❌ 已停滞：{len(dead)} 个")

    print(f"\n✅ 值得分析的仓库：")
    for r in worth:
        stars = r["stars"]
        lang = r["language"] or "-"
        pushed = r["pushed_at"][:10] if r["pushed_at"] else "?"
        desc = r["description"][:40] + "..." if len(r["description"]) > 40 else r["description"]
        print(f"   - {r['full_name']} (⭐{stars}, {lang}, {pushed})")
        if desc:
            print(f"     {desc}")

    # 交互式选择要深度分析的仓库
    print(f"\n是否深度分析某些仓库？输入序号（逗号分隔），或输入 s 跳过")
    for i, r in enumerate(worth):
        print(f"   [{i+1}] {r['full_name']}")
    choice = input("   > ").strip()

    if choice.lower() == "s" or not choice:
        print("⏭️  跳过深度分析")
        return

    manager = ProfileManager()
    for idx in choice.split(","):
        idx = idx.strip()
        if not idx.isdigit():
            continue
        i = int(idx) - 1
        if 0 <= i < len(worth):
            repo = worth[i]
            print(f"\n🔍 深度分析：{repo['full_name']}")
            owner_repo = repo["full_name"]
            if "/" in owner_repo:
                owner, repo_name = owner_repo.split("/", 1)
                data = analyzer.deep_analyze(owner, repo_name, args.github_user)
                if "error" in data:
                    print(f"   ❌ {data['error']}")
                else:
                    contrib = data.get("contribution_analysis", {})
                    print(f"   ⭐ {data['stars']} stars, 语言: {data['language_primary']}")
                    print(f"   📝 提交: {contrib.get('total_commits', 0)}"
                          f" (占比 {contrib.get('contribution_ratio', 0)})")
                    print(f"   🔀 PR: {contrib.get('pr_count', 0)}"
                          f" (已合并 {contrib.get('pr_merged', 0)})")
                    print(f"   👤 角色: {contrib.get('role', '')}")

                    # 交互式确认是否保存
                    save = input("   保存到信息库？[y/n] ").strip().lower()
                    if save in ("y", "yes"):
                        manager.add_entry(args.user_id, "github_repos", data)
                        print("   ✅ 已保存")


def _github_analyze(args):
    """深度分析单个仓库。"""
    print(f"🔍 深度分析仓库：{args.repo}")

    if "/" not in args.repo:
        print("❌ 仓库名格式应为 owner/repo")
        return

    if not _require_github_token():
        return

    analyzer = GitHubAnalyzer()
    owner, repo = args.repo.split("/", 1)
    data = analyzer.deep_analyze(owner, repo, args.github_user)

    if "error" in data:
        print(f"❌ {data['error']}")
        return

    contrib = data.get("contribution_analysis", {})
    print(f"\n📊 分析结果：")
    print(f"   仓库：{data.get('repo_full_name', '')}")
    print(f"   描述：{data.get('description', '')}")
    print(f"   ⭐ {data.get('stars', 0)} stars, {data.get('forks', 0)} forks")
    print(f"   主语言：{data.get('language_primary', '-')}")
    print(f"   提交：{contrib.get('total_commits', 0)}"
          f" / {contrib.get('total_repo_commits', 0)}"
          f" (占比 {contrib.get('contribution_ratio', 0)})")
    print(f"   PR：{contrib.get('pr_count', 0)}"
          f" (已合并 {contrib.get('pr_merged', 0)})")
    print(f"   角色：{contrib.get('role', '')}")
    print(f"   时间：{contrib.get('first_commit', '?')[:10]}"
          f" → {contrib.get('last_commit', '?')[:10]}")

    key_modules = contrib.get("key_modules", [])
    if key_modules:
        print(f"\n   关键模块：")
        for m in key_modules[:5]:
            tag = " (主要)" if m.get("is_primary") else ""
            print(f"   - {m['path']} ({m['changes']} 次变更){tag}")

    # 交互式填写个人贡献描述
    print(f"\n── 个人贡献描述（你做了什么，逐条输入，空行结束）──")
    contributions = []
    while True:
        line = input("> ").strip()
        if not line:
            break
        contributions.append(line)

    if contributions:
        data["extracted_contributions"] = contributions

    # 参考论文的 Author Contributions
    save = input("\n保存到信息库？[y/n] ").strip().lower()
    if save in ("y", "yes"):
        manager = ProfileManager()
        manager.add_entry(args.user_id, "github_repos", data)
        print(f"✅ 已保存到 {args.user_id} 的信息库")


def _github_update(args):
    """增量更新已存储的仓库。"""
    print(f"🔄 增量更新 GitHub 仓库...")

    if not _require_github_token():
        return

    manager = ProfileManager()
    profile = manager.load_profile(args.user_id)
    if not profile:
        print(f"❌ 用户信息库不存在：{args.user_id}")
        return

    stored_repos = profile.get("github_repos", [])
    if not stored_repos:
        print("ℹ️  信息库中没有 GitHub 仓库记录")
        return

    print(f"   共 {len(stored_repos)} 个已存储仓库")

    analyzer = GitHubAnalyzer()
    result = analyzer.incremental_update(stored_repos, args.github_user)

    skipped = result["skipped"]
    updated = result["updated"]
    errors = result["errors"]

    print(f"\n📊 更新结果：")
    print(f"   ⏭️  跳过（状态不变）：{len(skipped)} 个")
    print(f"   ✅ 已更新：{len(updated)} 个")
    print(f"   ❌ 失败：{len(errors)} 个")

    for u in updated:
        print(f"\n   ✅ {u['repo']} - {u['reason']}")
        # 更新信息库中的对应条目
        for i, r in enumerate(stored_repos):
            if r.get("repo_full_name") == u["repo"]:
                stored_repos[i] = u["data"]
                break

    for repo_name, err in errors:
        print(f"   ❌ {repo_name} - {err}")

    # 保存更新后的信息库
    if updated:
        manager.update_profile(args.user_id, {"github_repos": stored_repos})
        print(f"\n💾 信息库已更新")


# ═══════════════════════════════════════════════════════════
# 论文分析命令
# ═══════════════════════════════════════════════════════════

def cmd_paper(args):
    """论文分析。"""
    if not args.paper_action:
        print("❌ 请指定子命令：analyze")
        return

    if args.paper_action == "analyze":
        _paper_analyze(args)


def _paper_analyze(args):
    """从 URL 分析论文。"""
    print(f"📄 分析论文：{args.url}")

    analyzer = PaperAnalyzer()
    result = analyzer.analyze(args.url)

    if "error" in result:
        print(f"❌ {result['error']}")
        return

    print(f"\n📊 论文信息：")
    print(f"   标题：{result.get('title', '')}")
    print(f"   期刊/会议：{result.get('venue', '')}")
    print(f"   发表日期：{result.get('publish_date', '')}")
    print(f"   DOI：{result.get('doi', '-') or '-'}")
    print(f"   ArXiv：{result.get('arxiv_id', '-') or '-'}")

    authors = result.get("authors", [])
    if authors:
        print(f"   作者：{', '.join(a['name'] for a in authors[:5])}"
              + (f" 等 {len(authors)} 人" if len(authors) > 5 else ""))

    citations = result.get("citations", 0)
    if citations:
        print(f"   引用数：{citations}")

    if result.get("pdf_parsed"):
        print(f"\n   📝 解决的问题：")
        problem = result.get("problem_summary", "")
        print(f"   {problem[:200]}..." if len(problem) > 200 else f"   {problem}")

        results_summary = result.get("results_summary", [])
        if results_summary:
            print(f"\n   📊 主要成果：")
            for r in results_summary[:5]:
                print(f"   - {r[:100]}")

        # Author Contributions 参考
        author_contrib = result.get("author_contributions_raw", "")
        if author_contrib:
            print(f"\n   ℹ️  论文中的 Author Contributions 段落（供参考）：")
            print(f"   {author_contrib[:300]}...")

    # 交互式询问"你做了什么"
    if not args.non_interactive:
        print(f"\n── 个人贡献（你做了什么）──")
        print("   请描述你在这篇论文中的具体贡献（输入 's' 跳过）：")
        contribution = input("   > ").strip()
        if contribution.lower() == "s" or not contribution:
            print("   ⏭️  跳过（可稍后用 profile 补充）")
        else:
            result["user_contribution"] = contribution

    # 交互式标记作者位置
    if not args.non_interactive and authors:
        print(f"\n   作者列表（共 {len(authors)} 人）：")
        for i, a in enumerate(authors):
            print(f"   [{i+1}] {a['name']}")
        pos = input("   你是第几作者？（输入序号，或 s 跳过） ").strip()
        if pos.lower() != "s" and pos.isdigit():
            idx = int(pos) - 1
            if 0 <= idx < len(authors):
                for i, a in enumerate(authors):
                    a["is_me"] = (i == idx)
                result["authors"] = authors
                print(f"   ✅ 已标记：{authors[idx]['name']}")

    # 保存
    save = input("\n保存到信息库？[y/n] ").strip().lower()
    if save in ("y", "yes"):
        manager = ProfileManager()
        manager.add_entry(args.user_id, "publications", result)
        print(f"✅ 已保存到 {args.user_id} 的信息库")


# ═══════════════════════════════════════════════════════════
# 时间轴可视化命令
# ═══════════════════════════════════════════════════════════

def cmd_timeline(args):
    """生成知识库时间轴 HTML。"""
    print(f"📅 生成时间轴：{args.user_id}")

    manager = ProfileManager()
    profile = manager.load_profile(args.user_id)
    if not profile:
        print(f"❌ 用户信息库不存在：{args.user_id}")
        return

    # 提取事件
    events = extract_timeline_events(profile)
    if not events:
        print("❌ 信息库中没有可用的时间数据")
        return

    # 检测空白期
    gaps = detect_gaps(events, min_gap_months=args.min_gap)

    user_name = profile.get("basics", {}).get("name", args.user_id)

    print(f"\n📊 时间轴统计：")
    print(f"   总事件数：{len(events)}")
    print(f"   空白期数：{len(gaps)}")

    # 按类别统计
    type_counts = {}
    for e in events:
        type_counts[e.entry_type] = type_counts.get(e.entry_type, 0) + 1
    print(f"   类别分布：")
    type_labels = {
        "education": "教育", "work": "工作", "project": "项目",
        "github_repo": "GitHub", "publication": "论文", "award": "奖项",
    }
    for t, c in type_counts.items():
        print(f"     - {type_labels.get(t, t)}: {c}")

    if gaps:
        print(f"\n⚠️  检测到 {len(gaps)} 个空白期：")
        for g in gaps:
            print(f"   - {g['start'][:7]} → {g['end'][:7]}"
                  f" ({g['gap_months']} 个月)"
                  f" [{g['after_event']} → {g['before_event']}]")

    # 渲染 HTML
    html = render_html(events, user_name, gaps)

    output_path = Path(args.out)
    output_path.write_text(html, encoding="utf-8")
    print(f"\n✅ 时间轴已生成：{output_path.absolute()}")


# ═══════════════════════════════════════════════════════════
# 新鲜度检查命令
# ═══════════════════════════════════════════════════════════

def cmd_check_fresh(args):
    """检查外部数据新鲜度。"""
    print(f" freshness 检查：{args.user_id}")

    manager = ProfileManager()
    checker = FreshnessChecker(manager, threshold_days=args.days)
    report = checker.check(args.user_id)

    if report["is_fresh"]:
        print("✅ 所有外部数据在新鲜期内")
        return

    print(f"⚠️  检测到 {report['stale_count']} 个可能过期的条目：")
    print()

    stale = report["stale_entries"]
    for i, entry in enumerate(stale):
        days = entry.get("days_since_check", -1)
        if days >= 0:
            time_str = f"{days} 天前检查"
        else:
            time_str = "从未检查"
        print(f"   [{i+1}] [{entry['type']}] {entry['name']}")
        print(f"       最后检查：{time_str}")

    last_sync = report.get("last_sync_check", "")
    if last_sync:
        print(f"\n   上次全局同步：{last_sync}")

    print(f"\n💡 建议：{report['recommendation']}")
    print(f"   可用以下命令更新：")
    print(f"   - resume github update --user-id {args.user_id} --github-user <name>")
    print(f"   - resume paper analyze --user-id {args.user_id} --url <url>")


# ═══════════════════════════════════════════════════════════
# 辅助函数
# ═══════════════════════════════════════════════════════════

def load_jd(source: str) -> str:
    """加载 JD 文本。

    参数：
        source: JD 文件路径或文本

    返回：
        JD 文本
    """
    path = Path(source)
    if path.exists():
        return path.read_text(encoding="utf-8")
    else:
        # 假设是直接输入的文本
        return source


def _get_github_user(args, profile: dict) -> str:
    """从参数或信息库获取 GitHub 用户名。"""
    github_user = getattr(args, "github_user", None)
    if github_user:
        return github_user

    # 从信息库的 profiles 列表提取
    for p in profile.get("basics", {}).get("profiles", []):
        if p.get("network", "").lower() == "github":
            return p.get("username", "")

    # 交互式询问
    return input("   GitHub 用户名？ ").strip() or ""


def _require_github_token() -> bool:
    """GitHub 操作强制要求 token。"""
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return True

    print("❌ GitHub 操作需要先配置 GITHUB_TOKEN。")
    print("   这是强制要求，用来避免 GitHub API 限流和不完整数据。")
    print("   PowerShell 示例：")
    print('   $env:GITHUB_TOKEN = "你的_token"')
    print("   配置后再重试当前命令。")
    return False


def handle_interactive_questions(builder: ResumeBuilder, user_id: str,
                                  question_set: dict):
    """处理交互式问题。

    参数：
        builder: 构建器
        user_id: 用户 ID
        question_set: 问题集
    """
    questions = question_set.get("questions", [])

    for i, q in enumerate(questions):
        if q.get("status") != "pending":
            continue

        print(f"\n❓ 问题 {i+1}/{len(questions)} [{q['priority']}]:")
        print(f"   {q['question']}")

        if q.get("options"):
            print("   选项：")
            for opt in q["options"]:
                print(f"     - {opt['value']}: {opt['label']}")

        # 读取用户输入
        answer = input("   回答（输入 's' 跳过，'q' 退出）: ")

        if answer.lower() == 'q':
            break
        elif answer.lower() == 's':
            builder.question_generator.skip_question(question_set, q["id"])
        else:
            builder.question_generator.answer_question(question_set, q["id"], answer)

    # 更新信息库
    if any(q.get("status") == "answered" for q in questions):
        print("\n💾 更新信息库...")
        builder.update_profile_from_answers(user_id, question_set)
        print("✅ 信息库已更新")


if __name__ == "__main__":
    main()
