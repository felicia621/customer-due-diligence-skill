import os
from typing import Any

from dotenv import load_dotenv
load_dotenv()


class LLMClient:
    def __init__(self) -> None:
        self.api_key = os.getenv("RUIDONG_API_KEY") or os.getenv("OPENAI_API_KEY")
        self.base_url = os.getenv("RUIDONG_BASE_URL", "https://iruidong.com/v1")
        self.model = os.getenv("RUIDONG_MODEL", "ruidong-pro")
        self.temperature = float(os.getenv("LLM_TEMPERATURE", "0.2"))

        if not self.api_key:
            raise RuntimeError("未找到 API Key。请复制 .env.example 为 .env，并填写 RUIDONG_API_KEY。")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("未安装 openai 包。请先执行 pip install -r requirements.txt。") from exc

        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

    def chat(self, system: str, user: str) -> str:
        response: Any = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        return response.choices[0].message.content or ""
