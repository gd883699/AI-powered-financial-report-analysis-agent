from dataclasses import dataclass


@dataclass(frozen=True)
class ClientError:
    code: str
    message: str


def map_exception(exc: Exception) -> ClientError:
    text = str(exc).lower()
    if "401" in text or "api key" in text or "authentication" in text:
        return ClientError(
            code="MODEL_AUTH_FAILED",
            message="模型认证失败，请检查 DeepSeek API Key。",
        )
    if "429" in text or "rate limit" in text:
        return ClientError(
            code="MODEL_RATE_LIMITED",
            message="模型请求过于频繁，请稍后重试。",
        )
    if "timeout" in text or "timed out" in text:
        return ClientError(
            code="MODEL_TIMEOUT",
            message="模型响应超时，请重试。",
        )
    return ClientError(
        code="INTERNAL_ERROR",
        message="服务暂时不可用，请稍后重试。",
    )
