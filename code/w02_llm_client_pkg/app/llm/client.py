"""带超时 / 分类重试 / 日志的最小可用模型客户端。

Day 2 的核心产物。三个设计点，面试可以直接讲：
1. 配置用 dataclass，不散落全局变量
2. 重试要分类型：限流该等待，超时立刻重试，参数错误重试一万次也没用
3. 返回值带上 token 数，因为计费和成本分析都靠它
"""
import logging
import time

from openai import OpenAI

from app.llm.exceptions import LLMError, map_openai_error


from app.config import LLMConfig

log = logging.getLogger(__name__)


class LLMClient:
    def __init__(self, cfg: LLMConfig | None = None, timeout: float = 30.0):
        self.cfg = cfg or LLMConfig()
        self.cfg.validate()
        self.client = OpenAI(
            api_key=self.cfg.api_key,
            base_url=self.cfg.base_url,
            timeout=timeout,
        )

    def chat(
        self,
        prompt: str,
        system: str = "你是一个简洁的助手。",
        retries: int = 3,
    ) -> tuple[str, int]:
        """返回 (回答文本, 消耗 token 总数)。

        失败时抛出 LLMError 子类，不再返回 ("", 0)。
        调用方可以用 except LLMError 统一捕获，用 err.retryable 判断。
        """
        last_err: LLMError | None = None

        for i in range(retries):
            try:
                resp = self.client.chat.completions.create(
                    model=self.cfg.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                )
                return resp.choices[0].message.content or "", resp.usage.total_tokens

            except Exception as e:
                err = map_openai_error(e)

                if not err.retryable:
                    log.error("不可重试：%s", type(err).__name__)
                    raise err from e

                last_err = err
                if i < retries - 1:
                    wait = 2 ** i
                    log.warning(
                        "可重试 %s，%ss 后重试（第 %s/%s 次）",
                        type(err).__name__, wait, i + 1, retries,
                    )
                    time.sleep(wait)

        raise last_err



if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    c = LLMClient()
    ans, tokens = c.chat("用一句话解释什么是 RAG。")
    print(ans)
    print("tokens:", tokens)
