"""论文分析器。

流程：
1. resolve_url()    URL 识别 → 元数据（Crossref / ArXiv / HTML）
2. download_pdf()    PDF 获取（ArXiv / Unpaywall / 页面链接）
3. parse_pdf()       PyMuPDF 解析全文文本
4. extract_problem() 提取"解决什么问题"
5. extract_results() 提取"有什么成果"
6. fetch_citations() 引用数更新（Semantic Scholar）

注意：
- "你做了什么"不能自动提取，必须交互问用户
- 只存摘要不存全文
- 所有 API 免费，无需 token
"""

import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Optional

from ._cache import APICache


class PaperAnalyzer:
    """论文分析器。"""

    CROSSREF_API = "https://api.crossref.org/works"
    ARXIV_API = "http://export.arxiv.org/api/query"
    S2_API = "https://api.semanticscholar.org/graph/v1/paper"
    UNPAYWALL_API = "https://api.unpaywall.org/v2"

    def __init__(self, cache_dir: str = None, email: str = "user@example.com"):
        """初始化。

        参数：
            cache_dir: 缓存目录
            email: Unpaywall API 要求的邮箱
        """
        self.cache = APICache(cache_dir)
        self.email = email

    # ═══════════════════════════════════════════
    # 公开方法
    # ═══════════════════════════════════════════

    def resolve_url(self, url: str) -> dict:
        """识别 URL 类型并获取元数据。

        参数：
            url: 论文 URL（DOI / ArXiv / 其他）

        返回：
            {
                title, authors, venue, publish_date, doi,
                arxiv_id, abstract, url, source
            }
        """
        url = url.strip()

        # ArXiv URL
        arxiv_id = self._extract_arxiv_id(url)
        if arxiv_id:
            return self._get_arxiv_metadata(arxiv_id)

        # DOI URL
        doi = self._extract_doi(url)
        if doi:
            return self._get_crossref_metadata(doi)

        # 其他 URL：尝试抓取页面 HTML
        return self._scrape_page(url)

    def download_pdf(self, paper_info: dict) -> tuple[bool, Optional[bytes]]:
        """下载论文 PDF。

        参数：
            paper_info: resolve_url 返回的元数据

        返回：
            (是否成功, PDF 二进制内容)
        """
        url = paper_info.get("url", "")
        doi = paper_info.get("doi", "")
        arxiv_id = paper_info.get("arxiv_id", "")

        # 1. ArXiv PDF 直链
        if arxiv_id:
            pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
            pdf_data = self._http_get_binary(pdf_url)
            if pdf_data:
                return True, pdf_data

        # 2. Unpaywall 查询 OA 版本
        if doi:
            oa_url = self._get_unpaywall_pdf_url(doi)
            if oa_url:
                pdf_data = self._http_get_binary(oa_url)
                if pdf_data:
                    return True, pdf_data

        # 3. 尝试页面中的 PDF 链接
        if url:
            pdf_link = self._find_pdf_link_in_page(url)
            if pdf_link:
                pdf_data = self._http_get_binary(pdf_link)
                if pdf_data:
                    return True, pdf_data

        return False, None

    def parse_pdf(self, pdf_data: bytes) -> dict:
        """解析 PDF 全文文本。

        参数：
            pdf_data: PDF 二进制内容

        返回：
            {
                full_text: 全文文本,
                pages: 页数,
                sections: {section_name: text}
            }
        """
        try:
            import fitz  # PyMuPDF
        except ImportError:
            return {"error": "PyMuPDF (fitz) 未安装，无法解析 PDF"}

        try:
            import io
            doc = fitz.open(stream=pdf_data, filetype="pdf")
        except Exception as e:
            return {"error": f"PDF 解析失败: {e}"}

        full_text = ""
        for page in doc:
            full_text += page.get_text()

        doc.close()

        # 章节定位
        sections = self._locate_sections(full_text)

        return {
            "full_text": full_text,
            "pages": len(full_text) // 3000 + 1,  # 粗略估计
            "sections": sections,
        }

    def extract_problem(self, parsed: dict) -> str:
        """提取"在解决什么问题"。

        来源：Abstract 前 2 句 + Introduction 关键句。

        参数：
            parsed: parse_pdf 返回的结果

        返回：
            问题摘要文本
        """
        sections = parsed.get("sections", {})
        full_text = parsed.get("full_text", "")

        # 优先从 Introduction 提取关键句
        intro = sections.get("introduction", "")
        if intro:
            sentences = self._split_sentences(intro)
            problem_sentences = []
            for s in sentences[:10]:  # 前 10 句
                if self._is_problem_sentence(s):
                    problem_sentences.append(s)
            if problem_sentences:
                return " ".join(problem_sentences[:3])

        # 回退：从 Abstract 提取前 2 句
        abstract = sections.get("abstract", "")
        if abstract:
            sentences = self._split_sentences(abstract)
            if len(sentences) >= 2:
                return " ".join(sentences[:2])

        # 再回退：全文前 500 字符
        return full_text[:500].strip()

    def extract_results(self, parsed: dict) -> list[str]:
        """提取"有什么成果"。

        来源：Results / Experiments 段落中的量化指标句。

        参数：
            parsed: parse_pdf 返回的结果

        返回：
            成果摘要列表
        """
        sections = parsed.get("sections", {})
        results_text = (sections.get("results", "") +
                        " " + sections.get("experiments", ""))

        if not results_text:
            return []

        sentences = self._split_sentences(results_text)
        result_sentences = []

        for s in sentences:
            if self._is_result_sentence(s):
                # 清理句子
                s = s.strip()
                if len(s) > 10:
                    result_sentences.append(s)

        return result_sentences[:10]  # 最多 10 条

    def fetch_citations(self, doi: str) -> dict:
        """从 Semantic Scholar 获取引用数据。

        参数：
            doi: 论文 DOI

        返回：
            {citations, influential_citations, tldr}
        """
        if not doi:
            return {"citations": 0, "influential_citations": 0, "tldr": ""}

        url = f"{self.S2_API}/DOI:{doi}"
        params = {
            "fields": "citationCount,influentialCitationCount,tldr"
        }

        query = urllib.parse.urlencode(params)
        full_url = f"{url}?{query}"

        data = self._http_get_json(full_url)
        if data is None:
            return {"citations": 0, "influential_citations": 0, "tldr": ""}

        return {
            "citations": data.get("citationCount", 0),
            "influential_citations": data.get("influentialCitationCount", 0),
            "tldr": (data.get("tldr") or {}).get("text", ""),
        }

    def analyze(self, url: str) -> dict:
        """完整分析流程：URL → 元数据 → PDF → 三要素。

        "你做了什么"留空，由用户交互填写。

        参数：
            url: 论文 URL

        返回：
            完整的分析结果
        """
        now = datetime.now(timezone.utc).isoformat()

        # Step 1: 获取元数据
        meta = self.resolve_url(url)
        if "error" in meta:
            return meta

        # Step 2: 获取引用数据
        doi = meta.get("doi", "")
        if doi:
            citations = self.fetch_citations(doi)
            meta.update(citations)

        # Step 3: 下载 PDF 并解析
        pdf_ok, pdf_data = self.download_pdf(meta)
        meta["pdf_available"] = pdf_ok

        if pdf_ok and pdf_data:
            parsed = self.parse_pdf(pdf_data)
            if "error" not in parsed:
                meta["pdf_parsed"] = True
                meta["problem_summary"] = self.extract_problem(parsed)
                meta["results_summary"] = self.extract_results(parsed)

                # 尝试提取 Author Contributions
                sections = parsed.get("sections", {})
                meta["author_contributions_raw"] = sections.get(
                    "author_contributions", ""
                )
            else:
                meta["pdf_parsed"] = False
                meta["problem_summary"] = meta.get("abstract", "")
                meta["results_summary"] = []
        else:
            meta["pdf_parsed"] = False
            meta["problem_summary"] = meta.get("abstract", "")
            meta["results_summary"] = []

        # "你做了什么"留空
        meta["user_contribution"] = ""
        meta["source"] = "paper_import"
        meta["last_checked"] = now

        return meta

    # ═══════════════════════════════════════════
    # 内部方法：URL 识别
    # ═══════════════════════════════════════════

    def _extract_arxiv_id(self, url: str) -> str:
        """从 URL 中提取 ArXiv ID。"""
        # arxiv.org/abs/2506.12345 或 arxiv.org/pdf/2506.12345
        match = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]+)", url)
        if match:
            return match.group(1)
        # 旧格式 arxiv.org/abs/cs/0701001
        match = re.search(r"arxiv\.org/(?:abs|pdf)/([a-z\-]+/[0-9]+)", url)
        if match:
            return match.group(1)
        return ""

    def _extract_doi(self, url: str) -> str:
        """从 URL 中提取 DOI。"""
        # doi.org/10.1234/xxxx 或 dx.doi.org/10.1234/xxxx
        match = re.search(r"doi\.org/(10\.\d+/[^\s]+)", url)
        if match:
            return match.group(1).rstrip("/")
        return ""

    # ═══════════════════════════════════════════
    # 内部方法：元数据获取
    # ═══════════════════════════════════════════

    def _get_arxiv_metadata(self, arxiv_id: str) -> dict:
        """从 ArXiv API 获取元数据。"""
        url = f"{self.ARXIV_API}?id_list={arxiv_id}"
        xml_data = self._http_get_text(url)

        if not xml_data:
            return {"error": f"无法获取 ArXiv 数据: {arxiv_id}"}

        # 简单 XML 解析（不依赖 lxml）
        title = self._extract_xml_tag(xml_data, "title") or ""
        summary = self._extract_xml_tag(xml_data, "summary") or ""
        published = self._extract_xml_tag(xml_data, "published") or ""

        # 提取作者
        authors = []
        author_matches = re.findall(r"<name>(.+?)</name>", xml_data)
        for i, name in enumerate(author_matches):
            authors.append({"name": name, "position": i + 1, "is_me": False})

        # 清理标题（去掉换行和多余空格）
        title = re.sub(r"\s+", " ", title).strip()
        summary = re.sub(r"\s+", " ", summary).strip()

        return {
            "title": title,
            "authors": authors,
            "venue": f"ArXiv ({arxiv_id})",
            "publish_date": published[:10] if published else "",
            "date_precision": "day",
            "doi": "",
            "arxiv_id": arxiv_id,
            "abstract": summary,
            "url": f"https://arxiv.org/abs/{arxiv_id}",
            "source": "arxiv",
        }

    def _get_crossref_metadata(self, doi: str) -> dict:
        """从 Crossref API 获取元数据。"""
        url = f"{self.CROSSREF_API}/{doi}"
        data = self._http_get_json(url)

        if not data or "message" not in data:
            return {"error": f"无法获取 Crossref 数据: {doi}"}

        msg = data["message"]
        title_list = msg.get("title", [])
        title = title_list[0] if title_list else ""

        # 作者
        authors = []
        for i, a in enumerate(msg.get("author", [])):
            given = a.get("given", "")
            family = a.get("family", "")
            name = f"{given} {family}".strip()
            authors.append({
                "name": name,
                "position": i + 1,
                "is_me": False,
            })

        # 发表日期
        published = msg.get("published-print", msg.get("published-online", {}))
        date_parts = published.get("date-parts", [[]])
        if date_parts and date_parts[0]:
            parts = date_parts[0]
            if len(parts) >= 3:
                pub_date = f"{parts[0]:04d}-{parts[1]:02d}-{parts[2]:02d}"
                precision = "day"
            elif len(parts) >= 2:
                pub_date = f"{parts[0]:04d}-{parts[1]:02d}"
                precision = "month"
            else:
                pub_date = f"{parts[0]:04d}"
                precision = "year"
        else:
            pub_date = ""
            precision = "year"

        # 期刊/会议
        venue_list = msg.get("container-title", [])
        venue = venue_list[0] if venue_list else ""

        # 摘要（Crossref 有时有）
        abstract = msg.get("abstract", "")
        if abstract:
            # 去掉 XML 标签
            abstract = re.sub(r"<[^>]+>", "", abstract)

        return {
            "title": title,
            "authors": authors,
            "venue": venue,
            "publish_date": pub_date,
            "date_precision": precision,
            "doi": doi,
            "arxiv_id": "",
            "abstract": abstract,
            "url": f"https://doi.org/{doi}",
            "source": "crossref",
        }

    def _scrape_page(self, url: str) -> dict:
        """抓取页面 HTML，尝试提取论文元数据。"""
        html = self._http_get_text(url)
        if not html:
            return {"error": f"无法获取页面: {url}"}

        # 尝试从 meta 标签提取
        title = self._extract_meta(html, "citation_title") or ""
        doi = self._extract_meta(html, "citation_doi") or ""

        if doi:
            return self._get_crossref_metadata(doi)

        # 从 title 标签提取
        if not title:
            match = re.search(r"<title>(.+?)</title>", html, re.IGNORECASE)
            if match:
                title = match.group(1).strip()

        return {
            "title": title,
            "authors": [],
            "venue": "",
            "publish_date": "",
            "doi": doi,
            "arxiv_id": "",
            "abstract": "",
            "url": url,
            "source": "scraped",
        }

    # ═══════════════════════════════════════════
    # 内部方法：PDF 下载
    # ═══════════════════════════════════════════

    def _get_unpaywall_pdf_url(self, doi: str) -> str:
        """从 Unpaywall 查询 OA 版 PDF URL。"""
        url = f"{self.UNPAYWALL_API}/{doi}?email={self.email}"
        data = self._http_get_json(url)

        if not data:
            return ""

        best_oa = data.get("best_oa_location")
        if best_oa:
            return best_oa.get("url_for_pdf", "")

        return ""

    def _find_pdf_link_in_page(self, url: str) -> str:
        """在页面 HTML 中查找 PDF 链接。"""
        html = self._http_get_text(url)
        if not html:
            return ""

        # 查找 <a href="xxx.pdf">
        matches = re.findall(r'href="([^"]+\.pdf)"', html, re.IGNORECASE)
        if matches:
            # 处理相对 URL
            pdf_url = matches[0]
            if not pdf_url.startswith("http"):
                base = urllib.parse.urlparse(url)
                pdf_url = f"{base.scheme}://{base.netloc}/{pdf_url.lstrip('/')}"
            return pdf_url

        return ""

    # ═══════════════════════════════════════════
    # 内部方法：PDF 解析辅助
    # ═══════════════════════════════════════════

    def _locate_sections(self, text: str) -> dict:
        """定位论文章节。

        简单基于关键词匹配，不依赖复杂 NLP。
        """
        sections = {}

        # Abstract
        abstract_match = re.search(
            r"(?:Abstract|ABSTRACT)\s*\n(.+?)(?=\n\s*(?:1\.?\s*Introduction|I\.?\s*Introduction|Keywords|1\s+Intro))",
            text, re.DOTALL
        )
        if abstract_match:
            sections["abstract"] = abstract_match.group(1).strip()

        # Introduction
        intro_match = re.search(
            r"(?:1\.?\s*Introduction|I\.?\s*Introduction)\s*\n(.+?)(?=\n\s*(?:2\.?|II\.?\s*|Related\s+Work|Background))",
            text, re.DOTALL
        )
        if intro_match:
            sections["introduction"] = intro_match.group(1).strip()

        # Results / Experiments
        results_match = re.search(
            r"(?:3\.?\s*(?:Results|Experiments|Evaluation)|4\.?\s*(?:Results|Experiments|Evaluation)|Results|Experiments)\s*\n(.+?)(?=\n\s*(?:4\.?|5\.?|Discussion|Conclusion|IV\.?|V\.?\s*))",
            text, re.DOTALL
        )
        if results_match:
            sections["results"] = results_match.group(1).strip()

        # Author Contributions
        contrib_match = re.search(
            r"(?:Author Contributions|Author Contribution)\s*\n(.+?)(?=\n\s*(?:Acknowledgments|Acknowledgements|References|Funding))",
            text, re.DOTALL
        )
        if contrib_match:
            sections["author_contributions"] = contrib_match.group(1).strip()

        return sections

    def _split_sentences(self, text: str) -> list[str]:
        """简单分句。"""
        # 按句号+空格/换行分句
        sentences = re.split(r"(?<=[.!?])\s+", text)
        return [s.strip() for s in sentences if s.strip()]

    def _is_problem_sentence(self, sentence: str) -> bool:
        """判断是否是"问题"描述句。"""
        patterns = [
            r"(?i)we address",
            r"(?i)existing methods",
            r"(?i)remains an open",
            r"(?i)however.*cannot",
            r"(?i)challenge",
            r"(?i)limitation",
            r"(?i)difficult to",
            r"(?i)problem",
            r"(?i)propose",
            r"(?i)in this paper",
        ]
        return any(re.search(p, sentence) for p in patterns)

    def _is_result_sentence(self, sentence: str) -> bool:
        """判断是否是"成果"描述句（含量化指标）。"""
        patterns = [
            r"\d+\.?\d*\s*%",
            r"(?i)achieves?",
            r"(?i)improves?",
            r"(?i)outperforms?",
            r"(?i)state-of-the-art|SOTA",
            r"(?i)F1\s*score",
            r"(?i)accuracy",
            r"(?i)BLEU",
            r"(?i)baseline",
            r"(?i)x\s*faster",
            r"(?i)reduces?\s+by",
        ]
        return any(re.search(p, sentence) for p in patterns)

    # ═══════════════════════════════════════════
    # 内部方法：HTTP
    # ═══════════════════════════════════════════

    def _http_get_text(self, url: str) -> str:
        """HTTP GET 文本。"""
        try:
            req = urllib.request.Request(url)
            req.add_header("User-Agent", "resume-skill-paper-analyzer")
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception:
            return ""

    def _http_get_json(self, url: str) -> dict | None:
        """HTTP GET JSON。"""
        try:
            req = urllib.request.Request(url)
            req.add_header("User-Agent", "resume-skill-paper-analyzer")
            req.add_header("Accept", "application/json")
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            return None

    def _http_get_binary(self, url: str) -> bytes | None:
        """HTTP GET 二进制。"""
        try:
            req = urllib.request.Request(url)
            req.add_header("User-Agent", "resume-skill-paper-analyzer")
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except Exception:
            return None

    def _extract_xml_tag(self, xml: str, tag: str) -> str:
        """简单 XML 标签提取。"""
        match = re.search(rf"<{tag}[^>]*>(.+?)</{tag}>", xml, re.DOTALL)
        return match.group(1) if match else ""

    def _extract_meta(self, html: str, name: str) -> str:
        """从 HTML meta 标签提取内容。"""
        match = re.search(
            rf'<meta\s+name="{name}"\s+content="([^"]+)"',
            html, re.IGNORECASE
        )
        return match.group(1) if match else ""
