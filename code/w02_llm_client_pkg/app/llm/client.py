"""带超时 / 分类重试 / 日志的最小可用模型客户端。

Day 2 的核心产物。三个设计点，面试可以直接讲：
1. 配置用 dataclass，不散落全局变量
2. 重试要分类型：限流该等待，超时立刻重试，参数错误重试一万次也没用
3. 返回值带上 token 数，因为计费和成本分析都靠它
"""
import logging
import time

from openai import APIError, APITimeoutError, OpenAI, RateLimitError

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
        """返回 (回答文本, 消耗的 token 总数)。失败时返回 ("", 0)。"""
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
            except RateLimitError:
                wait = 2 ** i
                log.warning("触发限流，%ss 后重试（第 %s 次）", wait, i + 1)
                time.sleep(wait)
            except APITimeoutError:
                log.warning("请求超时，立即重试（第 %s 次）", i + 1)
            except APIError as e:
                log.error("接口错误，不再重试：%s", e)
                break
        return "", 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    c = LLMClient()
    ans, tokens = c.chat("用一句话解释什么是 RAG。")
    print(ans)
    print("tokens:", tokens)
