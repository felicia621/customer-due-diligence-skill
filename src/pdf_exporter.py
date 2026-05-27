from pathlib import Path


class PDFExporter:
    def export(self, html_path: Path, pdf_path: Path) -> None:
        try:
            from weasyprint import HTML
        except Exception as exc:
            raise RuntimeError(
                "未安装或无法使用 WeasyPrint。请先执行 pip install -r requirements.txt。"
            ) from exc
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        HTML(filename=str(html_path)).write_pdf(str(pdf_path))
