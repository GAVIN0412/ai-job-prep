"""Day 1 的起点：确认链路通不通。

只要能打印出回复和 token 数，Day 1 就算完成。
"""
import logging

from app.llm.client import LLMClient

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


def main() -> None:
    client = LLMClient()
    ans, tokens = client.chat("用一句话解释什么是 RAG。")
    print("-" * 40)
    print(ans)
    print("-" * 40)
    print("tokens:", tokens)


if __name__ == "__main__":
    main()
