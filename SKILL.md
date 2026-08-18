---
name: resume-toolkit
description: 面向清华大学学生的中文简历专家。信息库驱动，两阶段工作流：先建立个人信息库（GitHub/论文自动同步、新鲜度检查），再面向 JD 从信息库筛选、精简、交互生成一页纸简历。11 套主题渲染、PDF 导出、时间轴可视化。触发词：写简历、做简历、生成简历、简历模板、resume、CV、导出 PDF、预览简历、换主题、修改简历、发飞书、更新信息库、个人信息库、GitHub 仓库分析、论文解析、时间轴、知识库时间轴、新鲜度检查、匹配 JD、JD 匹配、JD 融入、贴合 JD、ATS 检查、简历优化、量化改写、简历诊断、一页纸简历。
author: 袁箐鸿、叶思萌
---

# Resume Toolkit

面向**清华大学学生**的简历专家。核心理念：**先建立个人信息库存储完整履历，再面向特定 JD 从信息库中筛选、精简、交互生成简历**。有 JD 则生成 JD 适配版，无 JD 则生成通用版。

## 两阶段工作流

```
阶段一：建立/更新个人信息库          阶段二：面向 JD 生成简历
┌──────────────────────────┐      ┌──────────────────────────┐
│  resume update           │      │  resume build            │
│  ├─ 基础信息/教育/工作    │      │  ├─ 新鲜度检查（Step 0） │
│  ├─ GitHub 仓库分析       │ ──▶ │  ├─ JD 分析              │
│  ├─ 论文解析              │      │  ├─ 经历筛选排序          │
│  ├─ 新鲜度检查            │      │  ├─ 内容精简（一页纸）    │
│  └─ 时间轴可视化          │      │  ├─ 交互式追问            │
└──────────────────────────┘      │  └─ 产出 YAML → PDF      │
                                  └──────────────────────────┘
```

**信息库 ≠ 简历**：信息库存储完整履历（不裁剪不修改），简历是面向特定岗位的定制产出。

## 模块一览

| 模块 | 路径 | 定位 |
|---|---|---|
| **resume-builder** | [modules/resume-builder/MODULE.md](modules/resume-builder/MODULE.md) | 渲染层：YAML + 主题 → HTML/PDF/Markdown，内置一页纸兜底 |
| **resume-optimizer** | [modules/resume-optimizer/MODULE.md](modules/resume-optimizer/MODULE.md) | 编排层：信息库 → JD 分析 → 筛选 → 精简 → 交互 → 产出 YAML |

### resume-optimizer 子模块

| 子模块 | 路径 | 职责 |
|---|---|---|
| **profile** | `profile/` | 信息库 CRUD、版本控制、描述符系统、新鲜度检查 |
| **jd** | `jd/` | JD 关键词提取、概念映射、质量评分 |
| **ranker** | `ranker/` | 5 维相关性评分、经历排序与 Top-N 选择 |
| **condenser** | `condenser/` | 双视角合并、弱动词替换、一页纸控制、表达优化 |
| **question** | `question/` | 缺失量化检测、模糊描述追问、JD 匹配确认 |
| **analyzers** | `analyzers/` | GitHub 仓库深度分析、论文 PDF 三要素提取 |
| **freshness** | `freshness/` | 外部数据过期检测、交互式更新提示 |
| **timeline** | `timeline/` | 时间轴事件提取、空白期检测、HTML 可视化 |
| **pipeline** | `pipeline/` | 编排所有子模块、新鲜度 Step 0 集成 |

## 路由规则

根据用户意图选择加载哪个模块的完整文档：

### → resume-optimizer（阶段一：信息库管理）

触发词：更新信息库、个人信息库、GitHub 仓库分析、论文解析、时间轴、知识库时间轴、新鲜度检查、导入仓库、导入论文

加载：[modules/resume-optimizer/MODULE.md](modules/resume-optimizer/MODULE.md)

### → resume-optimizer（阶段二：简历生成）

触发词：匹配 JD、JD 匹配、关键词覆盖率、JD 融入、贴合 JD、ATS 检查、简历体检、量化改写、简历诊断、简历优化、一键适配

加载：[modules/resume-optimizer/MODULE.md](modules/resume-optimizer/MODULE.md)

### → resume-builder（渲染导出）

触发词：写简历、做简历、生成简历、简历模板、resume、CV、导出 PDF、预览简历、换主题、修改简历、发飞书、一页纸简历

加载：[modules/resume-builder/MODULE.md](modules/resume-builder/MODULE.md)

## CLI 命令速查

所有命令通过统一入口 `resume_cli.py` 调用：

```bash
# ══ 阶段一：信息库管理 ══

# 首次建库 / 增量更新（含新鲜度检查）
python3 modules/resume-optimizer/scripts/resume_cli.py update <user_id> [--github-user <name>]

# GitHub 仓库分析
python3 .../resume_cli.py github search   --user-id <id> --github-user <name>    # 搜索+过滤漏斗
python3 .../resume_cli.py github analyze  --user-id <id> --github-user <name> --repo owner/repo  # 深度分析
python3 .../resume_cli.py github update   --user-id <id> --github-user <name>    # 增量更新

# 论文解析（URL → 元数据 → PDF → 三要素）
python3 .../resume_cli.py paper analyze --user-id <id> --url <paper_url>

# 时间轴可视化
python3 .../resume_cli.py timeline --user-id <id> --out timeline.html [--min-gap 3]

# 新鲜度检查
python3 .../resume_cli.py check-fresh --user-id <id> [--days 30]

# ══ 阶段二：简历生成 ══

# 构建 JD 适配版简历（有 JD）
python3 .../resume_cli.py build <user_id> --jd jd.txt [--interactive] [--verbose]

# 分析 JD（不生成简历）
python3 .../resume_cli.py analyze-jd jd.txt

# ══ 渲染导出 ══

# 渲染为 HTML/PDF（resume-builder）
python3 modules/resume-builder/scripts/render.py resume.yaml --theme modern --pdf
```

## 双视角采集原则

每条经历同时记录两个维度，构建真实贡献：

| 维度 | 含义 | 示例 |
|---|---|---|
| **项目背景** | 项目做了什么 | "广告投放系统，日服务 500 万次请求" |
| **个人贡献** | 你做了什么 | "独立完成 schema 化改造，CTR 提升 12%" |

GitHub 仓库分析自动提取事实指标（提交数/PR/角色/关键模块），个人贡献描述由用户交互填写。论文解析自动提取"解决什么问题"和"有什么成果"，"你做了什么"必须交互询问。

## 不编造原则

简历内容**绝不编造**。关键词融入按编造风险分级：

| 级别 | 策略 | 处理方式 |
|---|---|---|
| **可自动** | explicit + 置信度 ≥ 0.9 | 仅补规范名（tech 列表已有同义词） |
| **需确认** | tech_list / enrich / summary | 生成提问清单，不写入简历 |
| **禁止** | new_context | 归入确认清单提问，不新增虚假经历 |

## 一页纸约束

默认输出 A4 一页。resume-builder 内置兜底逻辑：内容超出一页时自动 CSS zoom 缩放（0.65–1.00），`--no-one-page` 可禁用。

## 清华特色资产

| 资产 | 路径 | 用途 |
|---|---|---|
| 院系课程映射 | [modules/resume-builder/assets/tsinghua/departments.yaml](modules/resume-builder/assets/tsinghua/departments.yaml) | 收集教育背景时推荐核心课程 |
| 经历类型模板 | [modules/resume-builder/assets/tsinghua/experience_types.yaml](modules/resume-builder/assets/tsinghua/experience_types.yaml) | SRT/国创/挑战杯/实验室科研等写作模板 |
| 奖学金体系 | [modules/resume-builder/assets/tsinghua/scholarships.yaml](modules/resume-builder/assets/tsinghua/scholarships.yaml) | 奖学金命名规范与排序 |
| 示例简历 | [modules/resume-builder/assets/examples/thu-cs-grad.yaml](modules/resume-builder/assets/examples/thu-cs-grad.yaml) | 清华计算机系应届生完整示例 |
