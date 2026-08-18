"""论文分析器测试。

使用 mock 数据，不依赖真实 API。
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analyzers.paper_analyzer import PaperAnalyzer


class TestPaperAnalyzer(unittest.TestCase):
    """PaperAnalyzer 测试。"""

    def setUp(self):
        import tempfile
        self.temp_dir = tempfile.mkdtemp()
        self.analyzer = PaperAnalyzer(cache_dir=self.temp_dir)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # ═══════════════════════════════════════════
    # URL 识别测试
    # ═══════════════════════════════════════════

    def test_extract_arxiv_id(self):
        """测试 ArXiv ID 提取。"""
        self.assertEqual(
            self.analyzer._extract_arxiv_id("https://arxiv.org/abs/2506.12345"),
            "2506.12345"
        )
        self.assertEqual(
            self.analyzer._extract_arxiv_id("https://arxiv.org/pdf/2506.12345"),
            "2506.12345"
        )
        self.assertEqual(
            self.analyzer._extract_arxiv_id("https://example.com/paper"),
            ""
        )

    def test_extract_doi(self):
        """测试 DOI 提取。"""
        self.assertEqual(
            self.analyzer._extract_doi("https://doi.org/10.1234/xxxx.yyyy"),
            "10.1234/xxxx.yyyy"
        )
        self.assertEqual(
            self.analyzer._extract_doi("https://example.com/paper"),
            ""
        )

    # ═══════════════════════════════════════════
    # 元数据获取测试
    # ═══════════════════════════════════════════

    @patch.object(PaperAnalyzer, '_http_get_text')
    def test_get_arxiv_metadata(self, mock_http):
        """测试 ArXiv 元数据获取。"""
        mock_http.return_value = """
        <entry>
            <title>Test Paper: A Novel Approach</title>
            <summary>This is the abstract.</summary>
            <published>2025-06-15T00:00:00Z</published>
            <author><name>Zhang San</name></author>
            <author><name>Li Si</name></author>
        </entry>
        """

        result = self.analyzer._get_arxiv_metadata("2506.12345")

        self.assertIn("Test Paper", result["title"])
        self.assertEqual(len(result["authors"]), 2)
        self.assertEqual(result["authors"][0]["name"], "Zhang San")
        self.assertEqual(result["authors"][1]["position"], 2)
        self.assertEqual(result["arxiv_id"], "2506.12345")
        self.assertIn("abstract", result)

    @patch.object(PaperAnalyzer, '_http_get_json')
    def test_get_crossref_metadata(self, mock_http):
        """测试 Crossref 元数据获取。"""
        mock_http.return_value = {
            "message": {
                "title": ["Crossref Test Paper"],
                "author": [
                    {"given": "Zhang", "family": "San"},
                    {"given": "Li", "family": "Si"},
                ],
                "container-title": ["ICML 2025"],
                "published-print": {"date-parts": [[2025, 6, 15]]},
                "abstract": "<p>Test abstract</p>",
            }
        }

        result = self.analyzer._get_crossref_metadata("10.1234/test")

        self.assertEqual(result["title"], "Crossref Test Paper")
        self.assertEqual(len(result["authors"]), 2)
        self.assertEqual(result["authors"][0]["name"], "Zhang San")
        self.assertEqual(result["venue"], "ICML 2025")
        self.assertEqual(result["publish_date"], "2025-06-15")
        self.assertEqual(result["date_precision"], "day")
        self.assertEqual(result["abstract"], "Test abstract")

    # ═══════════════════════════════════════════
    # PDF 解析辅助测试
    # ═══════════════════════════════════════════

    def test_split_sentences(self):
        """测试分句。"""
        text = "First sentence. Second one! Third? And last."
        sentences = self.analyzer._split_sentences(text)
        self.assertEqual(len(sentences), 4)

    def test_is_problem_sentence(self):
        """测试问题句识别。"""
        self.assertTrue(self.analyzer._is_problem_sentence(
            "However, existing methods cannot handle this."
        ))
        self.assertTrue(self.analyzer._is_problem_sentence(
            "We address the problem of efficiency."
        ))
        self.assertFalse(self.analyzer._is_problem_sentence(
            "The sky is blue."
        ))

    def test_is_result_sentence(self):
        """测试成果句识别。"""
        self.assertTrue(self.analyzer._is_result_sentence(
            "Our method achieves 92.3% accuracy on GLUE."
        ))
        self.assertTrue(self.analyzer._is_result_sentence(
            "Improves by 4.2% compared to baseline."
        ))
        self.assertFalse(self.analyzer._is_result_sentence(
            "The model has 12 layers."
        ))

    # ═══════════════════════════════════════════
    # 章节定位测试
    # ═══════════════════════════════════════════

    def test_locate_sections(self):
        """测试章节定位。"""
        text = """
Abstract
This paper addresses the problem of efficiency in NLP.
We propose a novel approach to language modeling.

1. Introduction
Existing methods fail to handle long sequences efficiently.
In this paper, we propose a new architecture.

2. Related Work
Some prior work exists.

3. Results
Our method achieves 92.3% accuracy on GLUE.
This improves by 4.2% over the baseline.
The model is 1.8x faster than previous approaches.

4. Conclusion
We presented an efficient approach.

Author Contributions
Z.S. designed the model and conducted experiments.

Acknowledgments
Thanks to everyone.
"""

        sections = self.analyzer._locate_sections(text)

        self.assertIn("abstract", sections)
        self.assertIn("introduction", sections)
        self.assertIn("results", sections)
        self.assertIn("author_contributions", sections)
        self.assertIn("92.3%", sections["results"])

    # ═══════════════════════════════════════════
    # 提取测试
    # ═══════════════════════════════════════════

    def test_extract_problem(self):
        """测试问题提取。"""
        parsed = {
            "sections": {
                "introduction": (
                    "Existing methods fail to handle long sequences "
                    "efficiently. We propose a new architecture."
                ),
                "abstract": "This paper addresses the problem of efficiency.",
            },
            "full_text": "",
        }

        result = self.analyzer.extract_problem(parsed)
        self.assertIn("fail", result.lower())

    def test_extract_problem_fallback_to_abstract(self):
        """测试问题提取回退到 abstract。"""
        parsed = {
            "sections": {
                "abstract": "This paper addresses the problem. Second sentence.",
            },
            "full_text": "",
        }

        result = self.analyzer.extract_problem(parsed)
        self.assertIn("problem", result.lower())

    def test_extract_results(self):
        """测试成果提取。"""
        parsed = {
            "sections": {
                "results": (
                    "Our method achieves 92.3% accuracy. "
                    "This improves by 4.2% over baseline. "
                    "The model is 1.8x faster."
                ),
            },
            "full_text": "",
        }

        results = self.analyzer.extract_results(parsed)
        self.assertGreater(len(results), 0)
        self.assertIn("92.3%", results[0])

    def test_extract_results_empty(self):
        """测试无结果时返回空列表。"""
        parsed = {"sections": {}, "full_text": ""}
        results = self.analyzer.extract_results(parsed)
        self.assertEqual(results, [])

    # ═══════════════════════════════════════════
    # 引用数测试
    # ═══════════════════════════════════════════

    @patch.object(PaperAnalyzer, '_http_get_json')
    def test_fetch_citations(self, mock_http):
        """测试引用数获取。"""
        mock_http.return_value = {
            "citationCount": 15,
            "influentialCitationCount": 3,
            "tldr": {"text": "A novel approach to efficiency"},
        }

        result = self.analyzer.fetch_citations("10.1234/test")
        self.assertEqual(result["citations"], 15)
        self.assertEqual(result["influential_citations"], 3)
        self.assertIn("novel", result["tldr"])

    def test_fetch_citations_no_doi(self):
        """测试无 DOI 时返回空。"""
        result = self.analyzer.fetch_citations("")
        self.assertEqual(result["citations"], 0)


if __name__ == "__main__":
    unittest.main()
