"""重试装饰器。

把「什么时候再试一次」从业务代码里抽出来，套在任何函数外面。

设计要点（面试可以直接讲）：
1. 指数退避：失败越多次，等得越久，给对方喘息时间
2. 抖动（jitter）：打破同步，避免惊群效应
3. 只重试可重试的异常：AuthError / BadRequestError 立刻穿透，不浪费时间
4. 最后一轮必须 raise：静默失败比报错危险十倍
5. functools.wraps：保留原函数名，否则日志里全是 wrapper

验证：
    python -m app.llm.retry
"""
import functools
import logging
import random
import time

from app.llm.exceptions import RetryableError

log = logging.getLogger(__name__)


def retry(
    max_attempts: int = 3,
    base: float = 1.0,
    cap: float = 30.0,
    retry_on: tuple[type[BaseException], ...] = (RetryableError,),
):
    """返回一个装饰器。用法：

        @retry(max_attempts=3, base=1.0)
        def chat(self, prompt): ...

    max_attempts  总调用次数（不是"额外重试次数"）
    base          第一次等待的基准秒数
    cap           单次等待的上限，防止 2**10 = 1024 秒这种离谱值
    retry_on      只有这些异常才重试，其余直接穿透
    """

    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)

                except retry_on as exc:
                    # 最后一轮了，没得再试，原样抛出
                    if attempt == max_attempts:
                        raise

                    delay = _compute_delay(attempt, base, cap)
                    log.warning(
                        "第 %d/%d 次失败 %s，%.2fs 后重试",
                        attempt, max_attempts, type(exc).__name__, delay,
                    )
                    time.sleep(delay)

        return wrapper

    return deco


def _compute_delay(attempt: int, base: float, cap: float) -> float:
    """第 attempt 次失败后该等多久。三个因子相乘，各自解决一个问题。

    attempt=1 -> 约 1s   attempt=2 -> 约 2s   attempt=3 -> 约 4s
    实际值会有 ±50% 的随机浮动，这是故意的。
    """
    # ① 指数部分：越撞越久
    backoff = base * 2 ** (attempt - 1)
    # ② 封顶：防止指数爆炸
    backoff = min(cap, backoff)
    # ③ 抖动：乘一个 0.5~1.5 的随机数，打破"所有客户端同时重试"
    return backoff * random.uniform(0.5, 1.5)


# ---------------------------------------------------------------- 自测


class _Fake429(RetryableError):
    """仅用于自测，模拟限流错误。"""


def _self_test() -> None:
    logging.basicConfig(level=logging.INFO, format="  %(message)s")

    print("=== 1. 一直失败：应该调用 3 次，然后抛出 ===")
    calls = {"n": 0}

    @retry(max_attempts=3, base=0.05, cap=1.0)
    def always_fail():
        calls["n"] += 1
        raise _Fake429(f"第 {calls['n']} 次调用被限流")

    t0 = time.perf_counter()
    try:
        always_fail()
    except _Fake429 as exc:
        print(f"  最终抛出: {type(exc).__name__}")
    print(f"  总调用次数: {calls['n']}（期望 3）")
    print(f"  总耗时: {time.perf_counter() - t0:.2f}s")

    print()
    print("=== 2. 第二次成功：应该调用 2 次，正常返回 ===")
    calls2 = {"n": 0}

    @retry(max_attempts=3, base=0.05)
    def fail_once():
        calls2["n"] += 1
        if calls2["n"] < 2:
            raise _Fake429("第一次失败")
        return "成功拿到结果"

    print("  返回:", fail_once(), f"| 调用次数: {calls2['n']}（期望 2）")

    print()
    print("=== 3. 不可重试的异常：应该 1 次就穿透 ===")
    calls3 = {"n": 0}

    @retry(max_attempts=3)
    def auth_fail():
        calls3["n"] += 1
        raise ValueError("这不是 RetryableError，不该重试")

    try:
        auth_fail()
    except ValueError as exc:
        print(f"  抛出: {type(exc).__name__}: {exc}")
    print(f"  调用次数: {calls3['n']}（期望 1，说明一次都没重试）")

    print()
    print("=== 4. 退避序列长什么样（base=1.0, cap=30）===")
    for a in range(1, 7):
        raw = min(30.0, 1.0 * 2 ** (a - 1))
        print(f"  第 {a} 次失败 -> 基准 {raw:>4.0f}s，"
              f"实际 {_compute_delay(a, 1.0, 30.0):>5.2f}s")


if __name__ == "__main__":
    _self_test()
