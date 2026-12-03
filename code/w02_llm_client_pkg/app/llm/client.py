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
from app.llm.retry import retry

log = logging.getLogger(__name__)


class LLMClient:
    def __init__(self, cfg: LLMConfig | None = None, timeout: float = 30.0):
        self.cfg = cfg or LLMConfig()
        self.cfg.validate()
        self.client = OpenAI(
            api_key=self.cfg.api_key,
            base_url=self.cfg.base_url,
            timeout=timeout,
            # SDK 默认 max_retries=2，会让「重试 3 次」变成 3×3=9 次请求、
            # 总耗时 22 秒。重试策略只能有一处，否则退避时间不可预测。
            max_retries=0,
        )

    @retry(max_attempts=3, base=1.0)
    def chat(
            self,
            prompt: str,
            system: str = "你是一个简洁的助手。",
    ) -> tuple[str, int]:
        t0 = time.perf_counter()
        try:
            resp = self.client.chat.completions.create(
                model=self.cfg.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            )
        except Exception as e:
            err = map_openai_error(e)
            # 可重试的失败不在这里记日志：要不要再试、等多久是 retry 装饰器的职责，
            # 它每一轮都会记一条。这里再记一条，等于同一次失败报两遍。
            if not err.retryable:
                log.error("不可重试 type=%s status=%s elapsed=%.0fms prompt=%r err=%s",
                          type(err).__name__, getattr(e, "status_code", "-"),
                          (time.perf_counter() - t0) * 1000,
                          truncate(prompt, 50), truncate(str(err), 120))
            raise err from e

        ans = resp.choices[0].message.content or ""
        tokens = resp.usage.total_tokens
        log.info("调用成功 model=%s tokens=%s latency=%.0fms prompt=%r",
                 self.cfg.model, tokens, (time.perf_counter() - t0) * 1000,
                 truncate(prompt, 50))
        return ans, tokens


if __name__ == "__main__":
    from app.llm.log import new_trace_id, setup_logging

    setup_logging("INFO")
    new_trace_id()

    c = LLMClient()
    ans, tokens = c.chat("用一句话解释什么是 RAG。")
    print(ans)
    print("tokens:", tokens)
