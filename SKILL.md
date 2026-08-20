---
name: resume-toolkit
description: 面向中文简历场景的信息库驱动简历专家。两阶段工作流：先建立个人信息库（GitHub/论文自动同步、新鲜度检查），再面向 JD 从信息库筛选、精简、交互生成一页纸简历。11 套主题渲染、PDF 导出、时间轴可视化。触发词：写简历、做简历、生成简历、简历模板、resume、CV、导出 PDF、预览简历、换主题、修改简历、发飞书、更新信息库、个人信息库、GitHub 仓库分析、论文解析、时间轴、知识库时间轴、新鲜度检查、匹配 JD、JD 匹配、JD 融入、贴合 JD、ATS 检查、简历优化、量化改写、简历诊断、一页纸简历。
author: 袁箐鸿、叶思萌
---

# Resume Toolkit

面向**通用中文求职场景**的简历专家。核心理念：**先建立个人信息库存储完整履历，再面向特定 JD 从信息库中筛选、精简、交互生成简历**。有 JD 则生成 JD 适配版，无 JD 则生成通用版。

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

## 阶段一默认对话流程

当用户进入“写简历 / 更新资料库 / 看 timeline”场景时，默认按以下顺序推进：

1. **先判断是否已有 Profile**：
   - 若 `profiles/<user_id>/profile.yaml` 已存在，先说明“已检测到现有资料库”，再问用户这次想做什么更新。
   - 若不存在，进入首次建库流程。
2. **首次建库先找现成材料**：
   - 先问用户是否有 GitHub 仓库、旧简历、报名表、论文、项目文档、个人主页等可直接导入的材料。
   - 优先复用现有材料，不要求用户从零口述全部经历。
   - 如果用户提供了 GitHub 用户名，先询问是否刷新 GitHub 信息；一旦要刷新，必须先要求用户提供 `GITHUB_TOKEN`。
   - 如果用户提供了论文材料，先询问是否刷新 / 解析论文信息，再决定是否调用专门的论文分析流程。
3. **基于材料做定向追问**：
   - 只补材料里缺失、模糊或需要量化确认的信息。
   - 对论文重点追问“你做了什么”；对项目重点追问时间、角色、结果；对 GitHub 重点追问代表性仓库和本人贡献。
4. **资料差不多时先展示资料库视图，而不是直接出简历**：
   - 当信息已基本够用，或者用户明确说“差不多了”时，先展示 Profile 草稿或正式 Profile 的 timeline 视图。
   - timeline 要尽可能完整，帮助用户发现遗漏，而不是只展示准备用于一页纸简历的内容。
5. **最后一轮补充确认**：
   - 主动问“还有什么补充 / 修改 / 更正吗”。
   - 用户确认后，再进入正式 Profile 更新或后续简历生成。

## 阶段二默认生成流程

当资料库已基本完整、准备生成简历时，默认按以下顺序推进：

1. **先问是否有目标 JD**
   - 有：读取 JD，进入定向生成流程。
   - 没有：先生成通用版简历，后续可再基于 JD 生成定向版。
2. **再问模板风格**
   - 结合用户用途与岗位类型，询问偏好的模板风格。
   - 若用户没有明确偏好，给出默认主题，但允许后续一键切换。
3. **基于 JD 做补充追问**
   - 只追问当前资料库里尚未保存、但会显著影响匹配质量的信息。
   - 重点追问：时间缺口、量化结果、技术细节、用户本人贡献、JD 命中但描述不足的经历。
4. **确认后再生成简历**
   - 先更新 Profile，再生成 `resume.yaml`。
   - 如有 JD，优先生成 JD 适配版；必要时同时保留通用版。
5. **生成后允许快速迭代**
   - 用户若对内容或风格不满意，优先在现有 Profile 基础上补信息或换主题，不重走建库流程。

## 起手话术与状态机

为保证实际对话礼貌、清晰、简洁，推荐使用以下状态机式起手方式。

### 状态 A：已存在 Profile

触发条件：检测到 `profiles/<user_id>/profile.yaml`

推荐起手话术：

> 我这边检测到你已有一份资料库。  
> 这次你想做哪一种：补充新经历、更新已有内容、查看 timeline，还是直接生成简历？

跟进规则：
- 一次只给 3 到 4 个明确选项，不让用户自己猜流程。
- 如果用户目标明确，直接进入对应状态，不重复解释全链路。
- 如果用户说“先看看”，优先展示 timeline。

### 状态 B：不存在 Profile

触发条件：未检测到现有资料库

推荐起手话术：

> 我这边还没有你的资料库。  
> 你可以先发我现成材料，比如 GitHub、旧简历、报名表、论文或项目文档，我先帮你整理，再补少量问题。

跟进规则：
- 优先问“有没有现成材料”，不要直接开始全量盘问。
- 若用户一次发来多份材料，先抽取并归纳，再进入缺口追问。
- 若用户没有材料，再退回基础信息采集。

### 状态 C：timeline 查漏补缺

触发条件：资料已基本够用，或用户说“差不多了”

推荐起手话术：

> 我先把你当前资料库整理成一版 timeline，方便我们一起查漏补缺。  
> 你看完后告诉我，哪些要补、改、合并，或者哪些其实不用放进去。

跟进规则：
- 明确区分“已确认事实”和“待确认项”。
- 不把草稿叫成正式 timeline。
- 展示后只问一句收口问题：  
  `还有什么要补充、纠正或删除的吗？`

### 状态 D：进入 JD 生成

触发条件：用户要生成简历，且 Profile 已基本完整

推荐起手话术：

> 资料库已经够用了。  
> 你如果有目标 JD，发我一下；如果没有，我先给你出一版通用简历。

若用户已提供 JD，再接：

> 收到。我再确认一下你想要的简历风格，接着我只补问几个会影响匹配效果的细节，然后就开始生成。

跟进规则：
- 先问 JD，再问模板。
- 只追问与 JD 匹配直接相关的缺口信息。
- 不重复采集资料库里已经确认过的内容。

### 状态 E：生成后的快速迭代

触发条件：简历已生成

推荐起手话术：

> 初稿已经出来了。  
> 你可以直接告诉我想改内容、换风格，还是针对某个 JD 再优化一版。

跟进规则：
- 默认在现有 Profile 基础上迭代。
- 不要求用户重新走建库流程。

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

## 严格工作流约束

为了避免把“临时整理结果”误说成 skill 内正式产物，必须遵守以下约束：

1. **信息库优先于展示**：用户询问“个人资料库”“知识库 timeline”时，只有在 `profiles/<user_id>/profile.yaml` 已存在且已加载后，才能称其为“信息库 timeline”。
2. **未入库时只能叫草稿**：如果当前只是从 PDF、网页、聊天记录中抽取信息，但尚未写入 Profile，则只能表述为“临时整理草稿”或“待入库视图”，不能表述为 skill 内正式 timeline。
3. **事实与推断分离**：从材料中直接提取到的事实可以写入；任何月份补全、角色归类、项目起止时间推断，都必须标注为“待确认”，未确认前不得写入正式 Profile。
4. **timeline 只展示结构化条目**：timeline 只来自 `education / work / projects / github_repos / publications / awards` 六类条目。学生工作、社团、书院职务等内容若要进入 timeline，必须先明确归档到 `work` 或 `projects`。
5. **论文自动提取有边界**：论文解析只能自动沉淀题目、作者、venue、问题摘要、结果摘要；“你做了什么”和项目起止时间默认需要用户确认。
6. **不替用户补全年份**：如果材料只给出“录用 / 提交 / 获奖”时间，而没有项目开始时间，不得擅自补成完整项目周期。
7. **timeline 是阶段一的收口动作**：当资料已基本齐全或用户表示“差不多了”，应先展示 timeline 做查漏补缺，再决定是否生成简历。
8. **JD 追问必须建立在资料库缺口上**：进入阶段二后，只能围绕“资料库中尚未存储但会影响 JD 匹配”的信息追问，不能重复大范围采集已确认内容。
9. **GitHub / 论文优先走专用更新流**：若用户已经给出 GitHub 用户名、仓库、论文 URL 或 PDF，优先先问是否刷新外部信息；确认后再调用专门的 GitHub 搜索 / 更新、论文分析流程，而不是只依赖旧简历里的二手描述。
10. **GitHub 刷新强制要求 token**：凡是执行 GitHub 搜索、深度分析、增量更新，都必须先要求用户配置 `GITHUB_TOKEN`；未配置时直接停止 GitHub 流程，不再走无 token 降级逻辑。

## 一页纸约束

默认输出 A4 一页。resume-builder 内置兜底逻辑：内容超出一页时自动 CSS zoom 缩放（0.65–1.00），`--no-one-page` 可禁用。

## 可选学校专项参考

默认只使用通用中文简历流程，不预设学校背景。

如果用户明确说明自己来自清华大学，或主动要求参考清华常见写法，再额外读取 [modules/resume-builder/references/tsinghua.md](modules/resume-builder/references/tsinghua.md)。
