"""Day 1 的起点：确认链路通不通。

只要能打印出回复和 token 数，Day 1 就算完成。
"""
from app.llm.client import LLMClient
from app.llm.log import new_trace_id, setup_logging


def main() -> None:
    setup_logging("INFO")   # 只在入口调一次，业务代码里不要 basicConfig
    new_trace_id()          # 本次运行的所有日志自动带同一个 trace_id

    client = LLMClient()
    ans, tokens = client.chat("用一句话解释什么是 RAG。")
    print("-" * 40)
    print(ans)
    print("-" * 40)
    print("tokens:", tokens)


if __name__ == "__main__":
    main()
