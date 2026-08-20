#!/usr/bin/env python3
"""Render resume.yaml into HTML (and optionally PDF).

Usage:
    python3 scripts/render.py <resume.yaml> [--theme classic] [--out-dir ./out] [--pdf]

Outputs:
    <out-dir>/resume.html
    <out-dir>/resume.pdf   (only if --pdf)
    <out-dir>/resume.json  (JSON Resume compatible mirror)

One-page fallback:
    默认开启 --one-page。生成 PDF 后检测页数，若超过一页，
    逐步注入 CSS zoom 缩放（0.95 → 0.65）直至能放进一页 A4。
    可用 --no-one-page 关闭。
"""

import argparse
import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

SKILL_DIR = Path(__file__).resolve().parent.parent
THEMES_DIR = SKILL_DIR / "assets" / "themes"

# 一页纸兜底：缩放尝试序列
_FIT_SCALES = [0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.65]


def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def embed_avatar(data: dict, resume_dir: Path) -> dict:
    """Resolve avatar path relative to resume.yaml and convert to base64 data URI."""
    avatar = (data.get("basics") or {}).get("avatar")
    if not avatar or avatar.startswith("data:") or avatar.startswith("http"):
        return data
    avatar_path = (resume_dir / avatar).resolve()
    if not avatar_path.is_file():
        print(f"⚠️  avatar not found: {avatar_path}", file=sys.stderr)
        return data
    mime = mimetypes.guess_type(str(avatar_path))[0] or "image/jpeg"
    b64 = base64.b64encode(avatar_path.read_bytes()).decode()
    data["basics"]["avatar"] = f"data:{mime};base64,{b64}"
    return data


def render_html(data: dict, theme: str) -> str:
    theme_dir = THEMES_DIR / theme
    if not (theme_dir / "template.html.j2").exists():
        raise SystemExit(f"❌ Theme not found: {theme_dir}")
    env = Environment(
        loader=FileSystemLoader(str(theme_dir)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    tmpl = env.get_template("template.html.j2")
    return tmpl.render(data=data)


def to_pdf(html: str, out_path: Path, base_url: Path,
           one_page: bool = True) -> None:
    """生成 PDF。

    优先用 WeasyPrint；不可用时回退到系统 Chrome/Edge headless。
    one_page=True 时启用一页纸兜底：生成后检测页数，超过一页则
    注入 CSS zoom 逐步缩放重试。
    """
    pdf_engine = _detect_pdf_engine()
    if pdf_engine == "weasyprint":
        _pdf_via_weasyprint(html, out_path, base_url)
    elif pdf_engine == "browser":
        _pdf_via_browser(html, out_path, base_url)
    else:
        raise SystemExit(
            "❌ 无可用 PDF 引擎。请安装 weasyprint 或 Chrome/Edge。\n"
            "   pip install weasyprint  (需要 GTK)\n"
            "   或安装 Chrome / Edge 浏览器"
        )

    if one_page:
        _fit_to_one_page(html, out_path, base_url, pdf_engine)


def _detect_pdf_engine() -> str:
    """检测可用的 PDF 引擎：weasyprint / browser / none。"""
    try:
        import weasyprint  # noqa: F401
        return "weasyprint"
    except Exception:
        pass
    if _find_browser():
        return "browser"
    return "none"


def _pdf_via_weasyprint(html: str, out_path: Path, base_url: Path) -> None:
    from weasyprint import HTML
    HTML(string=html, base_url=str(base_url)).write_pdf(str(out_path))


def _find_browser() -> str | None:
    """查找系统中的 Chrome 或 Edge 可执行文件路径。"""
    candidates = [
        # Chrome
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        # Edge
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        # macOS
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for p in candidates:
        if p and Path(p).is_file():
            return p
    for name in ["chrome", "chrome.exe", "google-chrome",
                 "msedge", "msedge.exe", "microsoft-edge"]:
        found = shutil.which(name)
        if found:
            return found
    return None


def _pdf_via_browser(html: str, out_path: Path, base_url: Path) -> None:
    """用 Chrome/Edge headless 模式把 HTML 渲染为 PDF。"""
    browser = _find_browser()
    if not browser:
        raise SystemExit("❌ 找不到 Chrome 或 Edge 浏览器")
    # 把 HTML 写到 base_url 下的临时文件，确保相对资源（字体/图片）能被加载
    tmp_html = Path(base_url) / ".render_tmp.html"
    tmp_html.write_text(html, encoding="utf-8")
    try:
        cmd = [
            browser,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            f"--print-to-pdf={out_path}",
            tmp_html.as_uri(),
        ]
        subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    finally:
        tmp_html.unlink(missing_ok=True)


def _count_pdf_pages(pdf_path: Path) -> int:
    """读取 PDF 页数。优先用 pypdf，回退到正则解析。"""
    if not pdf_path.exists():
        return -1
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(pdf_path)).pages)
    except Exception:
        pass
    try:
        data = pdf_path.read_bytes()
        return len(re.findall(rb"/Type\s*/Page[^s]", data))
    except Exception:
        return -1


def _inject_scale_css(html: str, scale: float) -> str:
    """注入 CSS zoom 缩放，用于一页纸压缩。"""
    css = (
        f'\n<style id="one-page-fit">'
        f'@page{{size:A4;margin:8mm}}'
        f'@media print{{html,body{{zoom:{scale};'
        f'-webkit-print-color-adjust:exact;print-color-adjust:exact}}}}'
        f'</style>\n</head>'
    )
    if "</head>" in html:
        return html.replace("</head>", css, 1)
    return html + css


def _fit_to_one_page(html: str, out_path: Path, base_url: Path,
                     pdf_engine: str) -> None:
    """一页纸兜底：检测页数，超过一页则逐步缩放重试。"""
    pages = _count_pdf_pages(out_path)
    if pages <= 1:
        return  # 已经是一页，无需处理

    print(f"   ⚠️  当前 {pages} 页，启动一页纸兜底...", file=sys.stderr)
    for scale in _FIT_SCALES:
        scaled_html = _inject_scale_css(html, scale)
        if pdf_engine == "weasyprint":
            _pdf_via_weasyprint(scaled_html, out_path, base_url)
        else:
            _pdf_via_browser(scaled_html, out_path, base_url)
        pages = _count_pdf_pages(out_path)
        if pages <= 1:
            print(f"   ✅ 已压缩到一页 (zoom={scale})", file=sys.stderr)
            return
    print(f"   ⚠️  已尽力压缩，仍为 {pages} 页", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("resume", help="path to resume.yaml")
    ap.add_argument("--theme", default=None, help="theme name (default: from data.meta.theme or 'classic')")
    ap.add_argument("--out-dir", default="./out", help="output directory")
    ap.add_argument("--no-avatar", action="store_true", help="strip avatar from output (use text-only header layout)")
    ap.add_argument("--pdf", action="store_true", help="also render PDF")
    ap.add_argument("--markdown", action="store_true", help="also render Markdown (for Feishu doc publishing)")
    ap.add_argument("--one-page", dest="one_page", action="store_true", default=True,
                    help="一页纸兜底：PDF 超过一页时自动缩放 (默认开启)")
    ap.add_argument("--no-one-page", dest="one_page", action="store_false",
                    help="关闭一页纸兜底，允许输出多页")
    args = ap.parse_args()

    resume_path = Path(args.resume).resolve()
    if not resume_path.exists():
        print(f"❌ resume file not found: {resume_path}", file=sys.stderr)
        return 2

    data = load_yaml(resume_path)
    embed_avatar(data, resume_dir=resume_path.parent)

    if args.no_avatar:
        data.get("basics", {}).pop("avatar", None)

    theme = args.theme or (data.get("meta") or {}).get("theme") or "classic"

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    html = render_html(data, theme)
    html_path = out_dir / "resume.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"✅ HTML written: {html_path}")

    # Also mirror data as JSON (JSON Resume-compatible superset)
    json_path = out_dir / "resume.json"
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ JSON written: {json_path}")

    if args.pdf:
        pdf_path = out_dir / "resume.pdf"
        to_pdf(html, pdf_path, base_url=resume_path.parent,
               one_page=args.one_page)
        print(f"✅ PDF written:  {pdf_path}")

    if args.markdown:
        from to_markdown import to_markdown
        md_path = out_dir / "resume.md"
        md_path.write_text(to_markdown(data), encoding="utf-8")
        print(f"✅ Markdown written: {md_path}")

    print(f"\n👉 在浏览器打开预览：file://{html_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
