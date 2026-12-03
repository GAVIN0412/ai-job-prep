"""日志：结构化 JSON + trace_id + 脱敏。

三个要点，面试可以直接讲：
1. 只在一处配置（setup_logging），业务代码只 getLogger(__name__)
2. trace_id 用 contextvars 而不是全局变量 —— 后者在并发协程里会串号
3. 日志里不能出现完整 key（真实事故高发点）
"""
import contextvars
import json
import logging
import sys
import uuid

# trace_id 的容器。default="-" 表示"还没被设置过"。
# 为什么用 contextvars 而不是全局变量：见 setup 时的注释
_trace_id: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")

# 记下 Python 原本的工厂函数，包装它而不是替换它
_old_factory = logging.getLogRecordFactory()


def _record_factory(*args, **kwargs):
    """每条日志记录被创建时，自动把当前上下文的 trace_id 塞进去。

    这是"业务代码不用手动传 trace_id"的关键：
    logging.info("xxx") 这一行只写了一句话，
    但 record 上已经多了 trace_id 字段，Formatter 就能取到。
    """
    record = _old_factory(*args, **kwargs)
    record.trace_id = _trace_id.get()
    return record


class JsonFormatter(logging.Formatter):
    """一行一条 JSON。人看着不如纯文本舒服，但机器能直接 grep / 聚合。"""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "trace_id": getattr(record, "trace_id", "-"),
        }
        # 有异常堆栈就一起带上，否则排查时只剩一句"出错了"
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setup_logging(level: str = "INFO") -> None:
    """在程序入口调用一次。业务代码里绝对不要再 basicConfig。"""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()  # 不清空会重复打印（root 自带一个 + 这个新的）
    root.addHandler(handler)
    root.setLevel(level)

    # 第三方库降噪：httpx/httpcore 每发一个请求就打一条 INFO，
    # 接上 RAG 之后一次问答十几条，业务日志会被彻底淹没。
    for noisy in ("httpx", "httpx2", "httpcore", "httpcore2", "openai._base_client"):
        logging.getLogger(noisy).setLevel("WARNING")

    logging.setLogRecordFactory(_record_factory)


def new_trace_id() -> str:
    """每次用户请求开头调一次，之后这条链上所有日志自动带上它。"""
    tid = uuid.uuid4().hex[:8]
    _trace_id.set(tid)
    return tid


def mask(secret: str, keep: int = 4) -> str:
    """key 只留前 4 后 4。日志里永远用这个，不直接打原文。"""
    if not secret:
        return "<empty>"
    if len(secret) <= keep * 2:
        return "*" * len(secret)
    return f"{secret[:keep]}***{secret[-keep:]}"


def truncate(text: str, limit: int = 100) -> str:
    """超长 prompt 截断，避免日志被大段文本淹掉。"""
    if len(text) <= limit:
        return text
    return text[:limit] + f"...(+{len(text) - limit})"
