"""配置集中在这一个文件里。

Day 2 的要求：key / base_url / model 都不能散落在代码里，
统一从这里读，改模型只改 .env，不动代码。
"""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class LLMConfig:
    api_key: str = os.getenv("API_KEY", "")
    base_url: str = os.getenv("BASE_URL", "")
    model: str = os.getenv("MODEL", "qwen-turbo")

    def validate(self) -> None:
        if not self.api_key:
            raise ValueError("API_KEY 为空：检查 .env 是否存在、是否调用了 load_dotenv()")
        if not self.base_url:
            raise ValueError("BASE_URL 为空：见 .env.example 里的三种方案")


if __name__ == "__main__":
    cfg = LLMConfig()
    # 用 repr 打印，能看见多余的空格和引号——401 错误多半出在这里
    print("api_key :", repr(cfg.api_key[:8]) + "...")
    print("base_url:", cfg.base_url)
    print("model   :", cfg.model)
