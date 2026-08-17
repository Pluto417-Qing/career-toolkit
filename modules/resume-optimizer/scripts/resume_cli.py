#!/usr/bin/env python
"""简历生成命令行工具。

整合所有模块提供完整的 CLI 接口。
"""

import argparse
import json
import sys
from pathlib import Path

# 添加模块路径
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from profile.profile_manager import ProfileManager, create_profile_from_resume
from jd.jd_analyzer import JDAnalyzer
from ranker.experience_ranker import ExperienceRanker
from condenser.content_condenser import ContentCondenser
from condenser.expression_optimizer import ExpressionOptimizer
from condenser.highlighter import Highlighter
from question.question_generator import QuestionGenerator
from pipeline.orchestrator import ResumeOrchestrator
from pipeline.template_system import TemplateManager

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
    # build 命令：构建简历
    # ═══════════════════════════════════════════
    build_parser = subparsers.add_parser("build", help="构建简历")
    build_parser.add_argument("user_id", help="用户 ID")
    build_parser.add_argument("--jd", required=True, help="JD 文件路径或文本")
    build_parser.add_argument("--out-dir", default="output", help="输出目录")
    build_parser.add_argument("--template", default="modern",
                              choices=["classic", "modern", "minimal", "creative"],
                              help="模板风格")
    build_parser.add_argument("--format", default="html",
                              choices=["html", "markdown", "json"],
                              help="输出格式")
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
                print("   ℹ️  刷新功能将在 P1 模块实现后启用")
            elif choice in ("逐个选择", "select", "s"):
                print("   ℹ️  刷新功能将在 P1 模块实现后启用")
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
        print("\n   ℹ️  GitHub 仓库分析将在 P1 模块实现后启用")
        print("   可以先用 profile add 手动添加仓库信息")
    if "3" in additions:
        print("\n   ℹ️  论文解析将在 P1 模块实现后启用")
        print("   可以先用 profile add 手动添加论文信息")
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
        print("   GitHub 仓库分析将在 P1 模块实现后可用")
        print("   现在可以先跳过，之后用 'resume update' 再添加")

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
    """逐个解决待确认条目。"""
    for p in pending:
        print(f"\n   [{p['type']}] {p['name']}")
        print(f"   待补充：{p['missing']}")
        answer = input("   请输入补充内容（输入 's' 跳过）: ").strip()
        if answer.lower() == "s":
            continue
        if answer:
            manager.update_entry(user_id, p["type"], p["id"], {
                "descriptor": {
                    "need_supplement": False,
                    "supplemented_value": answer,
                }
            })
            print("   ✅ 已更新")


def cmd_build(args):
    """构建简历。"""
    print(f"🔨 构建简历...")
    print(f"   用户 ID: {args.user_id}")
    print(f"   JD: {args.jd}")
    print(f"   模板: {args.template}")

    # 初始化构建器
    builder = ResumeBuilder()

    # 加载 JD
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
            if step.get("data"):
                for key, value in step["data"].items():
                    print(f"      - {key}: {value}")

    # 获取模板
    template_manager = TemplateManager()
    template = template_manager.get_template(args.template)
    if not template:
        print(f"❌ 模板不存在：{args.template}")
        return

    # 渲染
    output = template.render(result["resume"], args.format)

    # 保存
    output_path = Path(args.out_dir) / args.user_id / "resume.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(output, encoding="utf-8")

    print(f"\n✅ 简历已生成：{output_path}")
    print(f"   页数：{result['resume'].get('estimated_pages')}")
    print(f"   是否一页：{result['resume'].get('fits_one_page')}")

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