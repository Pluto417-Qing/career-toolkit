<h1 align="center">Career Toolkit for Tsinghua</h1>
<p align="center">给清华同学的 AI 简历与求职工具包：从经历梳理到一键生成可投递 PDF 简历。</p>

<p align="center">
  <img src="https://img.shields.io/badge/for-Tsinghua%20Students-7B1FA2"/>
  <img src="https://img.shields.io/badge/type-Agent%20Skill-5B6EE1"/>
  <img src="https://img.shields.io/badge/one--click-PDF%20Resume-E11D48"/>
  <img src="https://img.shields.io/badge/python-3.8+-blue"/>
  <img src="https://img.shields.io/badge/offline-rule%20based-0F766E"/>
  <img src="https://img.shields.io/badge/license-MIT-green"/>
</p>

> 非官方项目。面向清华本科生、研究生和刚毕业同学，帮助你把真实经历整理成结构化简历，并直接导出可投递的 HTML / PDF 版本。

---

## 为什么是给清华同学的

清华同学的经历往往很密集，但写进简历时容易变成零散清单：SRT、国创、挑战杯、实验室科研、大厂暑期实习、奖学金、学生工作、课程项目，每一类都需要不同的表达方式。

Career Toolkit 会围绕清华常见经历主动追问关键信息，把“我参与过一个项目”整理成招聘方能快速判断的证据：

| 你拥有的经历 | 它会帮你提炼成 |
|---|---|
| SRT / 国创 / 北创 | 课题、实验室、角色、方法、产出、量化指标 |
| 实验室科研 / 论文 | 研究方向、个人贡献、会议期刊、作者排序 |
| 挑战杯 / ICPC / 数模 | 赛事级别、奖项、排名、个人负责模块 |
| 大厂暑期实习 | 业务场景、技术栈、影响面、线上结果、return offer |
| 奖学金 / 荣誉 | 全称、级别、年份、排序和是否值得保留 |
| 学生工作 / 社团 | 组织角色、活动规模、实际产出，避免空泛描述 |

## 核心能力

- **清华信息库**：内置院系、专业、核心课程、奖学金和常见经历模板。
- **对话式简历生成**：不用自己填 YAML，Agent 通过追问帮你收集、归纳、校验。
- **一键 PDF 简历**：从示例或你的 `resume.yaml` 直接渲染 `resume.pdf`，适合网申、邮件投递和导师 review。
- **11 套中文简历主题**：适配互联网、科研、留学、产品、设计和通用投递场景。
- **JD 匹配与一键适配**：输出关键词覆盖率、gap 分类、通用版和 JD 定制版。
- **ATS 与 Bullet 诊断**：检查联系方式、时间格式、敏感字段、弱动词、缺少结果和缺少量化。
- **本地离线运行**：简历和 JD 默认只在本地文件中处理，不依赖外部 API。

## 适合谁

| 人群 | 推荐用法 |
|---|---|
| 低年级同学 | 先用 Career Planner 梳理方向和经历资产 |
| 暑期实习投递 | 用 Resume Builder 生成一页简历，再用 Optimizer 针对 JD 调整 |
| 秋招同学 | 为不同公司维护通用版、算法版、前端版、产品版 |
| 科研/留学申请 | 选择 academic 主题，突出论文、科研项目和课程 |
| 已有简历的同学 | 直接导入现有 `resume.yaml`，做 ATS、JD 匹配和 bullet 改写 |

## 一句话工作流

```text
聊天收集经历 -> 生成 resume.yaml -> 选择主题 -> 渲染 HTML/PDF
             -> 匹配目标 JD -> 生成通用版 + JD 适配版 -> 诊断和微调
```

## 一键生成 PDF 简历

安装依赖：

```bash
pip install PyYAML Jinja2 jsonschema jieba
pip install weasyprint  # 可选，用于 PDF 导出
```

用清华计算机系示例一键生成 PDF：

```bash
python3 modules/resume-builder/scripts/render.py \
  modules/resume-builder/assets/examples/thu-cs-grad.yaml \
  --theme modern \
  --out-dir ./output \
  --pdf
```

生成结果会出现在 `./output/resume.html`、`./output/resume.pdf` 和 `./output/resume.json`。换成你自己的简历时，只需要把示例 YAML 路径替换成你的 `resume.yaml`。

根据 JD 做匹配分析：

```bash
python3 modules/resume-optimizer/scripts/jd_match.py \
  demo/resume-demo.yaml \
  --jd demo/jd-bytedance.txt
```

一键生成“通用版 + JD 适配版”：

```bash
python3 modules/resume-optimizer/scripts/jd_optimize.py \
  demo/resume-demo.yaml \
  --jd demo/jd-bytedance.txt \
  --out-dir ./output
```

## 主题画廊

内置 11 套主题，每套支持头像/无头像两版。清华同学常用建议：

| 主题 | 适合场景 |
|---|---|
| `modern` / `tech` | 互联网研发、AI Infra、前端、后端、算法工程 |
| `academic` | 科研实习、留学申请、导师推荐、论文经历突出 |
| `compact` | 经历很多但需要压到一页 |
| `classic` / `minimal` | 银行、国企、事业单位、泛行业投递 |
| `creative` / `infographic` | 产品、设计、运营、作品集导向岗位 |

<table>
<tr>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/classic-avatar/resume.png" width="320"/><br/><b>Classic</b></td>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/modern-avatar/resume.png" width="320"/><br/><b>Modern</b></td>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/minimal-avatar/resume.png" width="320"/><br/><b>Minimal</b></td>
</tr>
<tr>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/elegant-avatar/resume.png" width="320"/><br/><b>Elegant</b></td>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/compact-avatar/resume.png" width="320"/><br/><b>Compact</b></td>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/academic-avatar/resume.png" width="320"/><br/><b>Academic</b></td>
</tr>
<tr>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/infographic-avatar/resume.png" width="320"/><br/><b>Infographic</b></td>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/creative-avatar/resume.png" width="320"/><br/><b>Creative</b></td>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/executive-avatar/resume.png" width="320"/><br/><b>Executive</b></td>
</tr>
<tr>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/metro-avatar/resume.png" width="320"/><br/><b>Metro</b></td>
<td align="center"><img src="https://raw.githubusercontent.com/Pluto417-Qing/career-toolkit/gh-pages/tech-avatar/resume.png" width="320"/><br/><b>Tech</b></td>
<td></td>
</tr>
</table>

---

## 它怎么帮你写清华经历

不要写成：

```text
参与 SRT 项目，负责模型相关工作，学习了很多机器学习知识。
```

更适合写成：

```text
在智能技术与系统实验室参与 SRT 项目「基于图神经网络的推荐系统」，
负责特征工程和模型训练，对比基线 Recall@10 提升 8.3%，产出 1 篇 ICASSP 投稿。
```

工具会优先追问真实证据：你的角色、课题名、实验室或组织、技术栈、数据规模、排名、奖项、论文、上线结果。信息不够时不会替你编造，只会列出需要确认的问题。

## 模块一览

| 模块 | 路径 | 定位 |
|---|---|---|
| **Career Planner** | `modules/career-planner/` | 画像收集、Holland 测评、路径规划和行动报告 |
| **Resume Builder** | `modules/resume-builder/` | 简历结构化、Schema 校验、HTML/PDF/Markdown/JSON 导出 |
| **Resume Optimizer** | `modules/resume-optimizer/` | JD 匹配、ATS 检查、Bullet 改写、一键 JD 适配 |

## 清华素材目录

| 路径 | 内容 |
|---|---|
| `modules/resume-builder/assets/examples/thu-cs-grad.yaml` | 清华计算机系应届生示例简历 |
| `modules/resume-builder/assets/tsinghua/departments.yaml` | 清华院系、专业和核心课程映射 |
| `modules/resume-builder/assets/tsinghua/experience_types.yaml` | SRT、国创、挑战杯、科研、实习等经历模板 |
| `modules/resume-builder/assets/tsinghua/scholarships.yaml` | 清华奖学金和荣誉写法规范 |

---

## 安装

在你使用的 Agent 中直接发送：

```
帮我安装这个 skill: https://github.com/Pluto417-Qing/career-toolkit
```

### 手动安装

```bash
git clone https://github.com/Pluto417-Qing/career-toolkit.git
cd career-toolkit
pip install PyYAML Jinja2 jsonschema jieba
pip install weasyprint  # 可选，PDF 导出
```

### 各 Agent / IDE 接入方式

| Agent / IDE | 接入方法 |
|---|---|
| Trae | 克隆到 `~/.trae/skills/career-toolkit` |
| Cursor | 克隆到 `~/.cursor/skills/career-toolkit`，或在 `.cursor/rules/` 中引用 |
| Windsurf | 克隆到 `~/.windsurf/skills/career-toolkit` |
| Claude Code | 将仓库路径加入项目 `AGENTS.md` 或 `~/.claude/settings.json` 的 skills 列表 |
| Codex (OpenAI) | 在 `codex.yaml` 中注册为 tool，或放入 `~/.codex/skills/` |
| OpenClaw | 在 `.openclaw/config.yaml` 的 `skills` 字段添加本地路径或远程 URL |
| Hermes | 在 `hermes.config.json` 的 `plugins` 中添加仓库路径 |
| 通用 | 克隆到任意目录，在你的 Agent 配置中指向该路径即可 |

---

## 技术特点

| 层 | 技术选型 |
|---|---|
| 数据层 | YAML + JSON Schema 校验 |
| 渲染层 | Jinja2 模板 + 纯 CSS |
| 导出层 | WeasyPrint / Chrome Headless / Markdown / JSON Resume |
| 测评层 | Python + YAML 题库 |
| 优化层 | 关键词提取 + 同义词库 + 规则引擎 |

模块间通过文件解耦，可单独使用，也可以串成完整求职流程。

---

## License

MIT
