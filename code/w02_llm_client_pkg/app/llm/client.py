"""带超时 / 分类重试 / 日志的最小可用模型客户端。

Day 2 的核心产物。三个设计点，面试可以直接讲：
1. 配置用 dataclass，不散落全局变量
2. 重试要分类型：限流该等待，超时立刻重试，参数错误重试一万次也没用
3. 返回值带上 token 数，因为计费和成本分析都靠它
"""
import logging
import time

from openai import OpenAI

from app.config import LLMConfig
from app.llm.exceptions import LLMError, map_openai_error
from app.llm.log import truncate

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
            t0 = time.perf_counter()
            try:
                resp = self.client.chat.completions.create(
                    model=self.cfg.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                )
                ans = resp.choices[0].message.content or ""
                tokens = resp.usage.total_tokens
                log.info(
                    "调用成功 model=%s tokens=%s latency=%.0fms prompt=%r",
                    self.cfg.model, tokens,
                    (time.perf_counter() - t0) * 1000,
                    truncate(prompt, 50),
                )
                return ans, tokens

            except Exception as e:
                err = map_openai_error(e)
                elapsed = (time.perf_counter() - t0) * 1000

                # 分支一：不可重试，立刻抛出
                if not err.retryable:
                    log.error(
                        "不可重试 type=%s status=%s attempt=%d/%d elapsed=%.0fms prompt=%r err=%s",
                        type(err).__name__,
                        getattr(e, "status_code", "-"),
                        i + 1, retries, elapsed,
                        truncate(prompt, 50),
                        truncate(str(err), 120),
                    )
                    raise err from e

                # 分支二：可重试，等待后再来
                last_err = err
                if i < retries - 1:
                    wait = 2 ** i
                    log.warning(
                        "可重试 type=%s attempt=%d/%d elapsed=%.0fms wait=%ss prompt=%r err=%s",
                        type(err).__name__,
                        i + 1, retries, elapsed, wait,
                        truncate(prompt, 50),
                        truncate(str(err), 120),
                    )
                    time.sleep(wait)

        raise last_err



if __name__ == "__main__":
    from app.llm.log import new_trace_id, setup_logging

    setup_logging("INFO")
    new_trace_id()

    c = LLMClient()
    ans, tokens = c.chat("用一句话解释什么是 RAG。")
    print(ans)
    print("tokens:", tokens)
