from pathlib import Path
from jinja2 import Environment, FileSystemLoader

from .utils import save_text


class ReportBuilder:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self.env = Environment(loader=FileSystemLoader(project_root / "templates"), autoescape=True)

    def build_html(self, data: dict, output_html: Path) -> str:
        template = self.env.get_template("report_template.html")
        css = (self.project_root / "templates/report_style.css").read_text(encoding="utf-8")
        html = template.render(css=css, **data)
        save_text(output_html, html)
        return html
