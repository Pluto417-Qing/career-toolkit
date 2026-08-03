"""批量渲染 11 个主题的简历 PDF（使用 render.py 内置的一页纸兜底）。"""

import sys
from pathlib import Path

base_dir = Path(__file__).resolve().parent

# 导入 resume-builder 的 render 模块
import importlib.util
render_path = base_dir / "modules" / "resume-builder" / "scripts" / "render.py"
spec = importlib.util.spec_from_file_location("render", render_path)
render_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render_module)

load_yaml = render_module.load_yaml
render_html = render_module.render_html
to_pdf = render_module.to_pdf
count_pages = render_module._count_pdf_pages

THEMES = [
    "academic", "classic", "compact", "creative", "elegant", "executive",
    "infographic", "metro", "minimal", "modern", "tech",
]


def main():
    resume_path = base_dir / "test_resume.yaml"
    out_dir = base_dir / "output" / "pdfs"
    out_dir.mkdir(parents=True, exist_ok=True)

    data = load_yaml(resume_path)
    base_url = resume_path.parent

    print(f"📝 简历: {resume_path.name}")
    print(f"📁 输出: {out_dir}\n")

    success = 0
    for theme in THEMES:
        print(f"📄 [{theme}] 渲染...", end=" ")
        try:
            html = render_html(data, theme)
            html_path = out_dir / f"resume_{theme}.html"
            html_path.write_text(html, encoding="utf-8")

            pdf_path = out_dir / f"resume_{theme}.pdf"
            # 调用 render.py 内置的 to_pdf，一页纸兜底默认开启
            to_pdf(html, pdf_path, base_url=base_url, one_page=True)

            pages = count_pages(pdf_path)
            size_kb = pdf_path.stat().st_size / 1024
            mark = "✅" if pages == 1 else "❌"
            print(f"{mark} {pages} 页 ({size_kb:.0f} KB)")
            if pages == 1:
                success += 1
        except Exception as e:
            print(f"❌ 失败: {e}")

    print(f"\n📊 一页: {success}/{len(THEMES)}")
    print(f"📁 目录: {out_dir.absolute()}")


if __name__ == "__main__":
    main()