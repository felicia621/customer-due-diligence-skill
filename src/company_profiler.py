from pathlib import Path
from jinja2 import Template

from .llm_client import LLMClient
from .utils import extract_json, load_text


class CompanyProfiler:
    def __init__(self, llm: LLMClient, project_root: Path) -> None:
        self.llm = llm
        self.project_root = project_root

    def identify(self, company_name: str) -> dict:
        prompt = Template(load_text(self.project_root / "prompts/01_company_identification.md")).render(
            company_name=company_name
        )
        text = self.llm.chat("你擅长企业主体识别，只输出 JSON。", prompt)
        return extract_json(text)

    def build_search_keywords(self, company_profile: dict) -> list[str]:
        name = company_profile.get("company_name") or company_profile.get("正式名称") or ""
        en = company_profile.get("english_name") or company_profile.get("英文名称") or ""
        base = name or en
        keywords = [
            f"{base} 公司业务 概览",
            f"{base} 2023 2024 2025 战略 动向",
            f"{base} AI 应用 智能化",
            f"{base} 数字化转型 智能制造 数据治理",
            f"{base} 年报 战略 AI",
        ]
        if en:
            keywords.append(f"{en} annual report AI strategy manufacturing")
        return keywords
