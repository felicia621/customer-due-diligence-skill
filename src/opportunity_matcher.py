from pathlib import Path
from jinja2 import Template

from .llm_client import LLMClient
from .utils import extract_json, load_text, load_yaml


class OpportunityMatcher:
    def __init__(self, llm: LLMClient, project_root: Path) -> None:
        self.llm = llm
        self.project_root = project_root
        self.capabilities = load_yaml(project_root / "config/isoftstone_capabilities.yaml")
        self.industry_rules = load_yaml(project_root / "config/industry_rules.yaml")

    def match(self, customer_profile: dict, industry_hint: str | None = None) -> dict:
        prompt = Template(load_text(self.project_root / "prompts/05_capability_matching.md")).render(
            customer_profile=customer_profile,
            industry_rules=self.industry_rules,
            capabilities=self.capabilities,
            industry_hint=industry_hint or "",
        )
        text = self.llm.chat("你是软通动力售前咨询顾问，只输出 JSON。", prompt)
        return extract_json(text)
