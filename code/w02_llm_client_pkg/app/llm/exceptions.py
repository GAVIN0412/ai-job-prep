import openai


class LLMError(Exception):
    retryable = False


class RetryableError(LLMError):
    retryable = True

class RateLimitError(RetryableError):
    pass

class ServerError(RetryableError):
    pass

class NetworkError (RetryableError):
    pass

class AuthError (LLMError):
    pass

class BadRequestError(LLMError):
    pass

class FatalError (LLMError):
    pass

def map_openai_error(e: Exception) -> LLMError:
    """把 openai SDK 的异常翻译成本项目自己的异常类型。"""

    if isinstance(e, openai.AuthenticationError):
        return AuthError(str(e))

    if isinstance(e, openai.RateLimitError):
        return RateLimitError(str(e))

    if isinstance(e, openai.APITimeoutError):
        return NetworkError(str(e))

    if isinstance(e, openai.APIConnectionError):
        return NetworkError(str(e))

    if isinstance(e, openai.BadRequestError):
        return BadRequestError(str(e))

    if isinstance(e, openai.APIStatusError) and e.status_code >= 500:
        return ServerError(str(e))

    return FatalError(str(e))
