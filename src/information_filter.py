from pathlib import Path
from jinja2 import Template

from .llm_client import LLMClient
from .utils import extract_json, load_text


class InformationFilter:
    def __init__(self, llm: LLMClient, project_root: Path) -> None:
        self.llm = llm
        self.project_root = project_root

    def filter(self, search_results: list[dict]) -> dict:
        prompt = Template(load_text(self.project_root / "prompts/03_information_filtering.md")).render(
            search_results=search_results
        )
        text = self.llm.chat("你擅长公开信息筛选和事实核验，只输出 JSON。", prompt)
        return extract_json(text)

    def structure(self, filtered_information: dict) -> dict:
        prompt = Template(load_text(self.project_root / "prompts/04_customer_structuring.md")).render(
            filtered_information=filtered_information
        )
        text = self.llm.chat("你是数字化转型咨询顾问，只输出 JSON。", prompt)
        return extract_json(text)
