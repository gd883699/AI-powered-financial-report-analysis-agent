import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ClientError:
    code: str
    message: str


def map_exception(exc: Exception) -> ClientError:
    missing = object()
    status_code = getattr(exc, "status_code", missing)
    if status_code is not missing:
        if status_code == 401:
            return ClientError(
                code="MODEL_AUTH_FAILED",
                message="模型认证失败，请检查 DeepSeek API Key。",
            )
        if status_code == 429:
            return ClientError(
                code="MODEL_RATE_LIMITED",
                message="模型请求过于频繁，请稍后重试。",
            )
        return ClientError(
            code="INTERNAL_ERROR",
            message="服务暂时不可用，请稍后重试。",
        )

    text = str(exc).lower()
    if re.search(r"\b401\b|\b(?:api[ -]key|x-api-key|authentication|unauthorized)\b", text):
        return ClientError(
            code="MODEL_AUTH_FAILED",
            message="模型认证失败，请检查 DeepSeek API Key。",
        )
    if re.search(r"\b429\b|\brate limit\b|\btoo many requests\b", text):
        return ClientError(
            code="MODEL_RATE_LIMITED",
            message="模型请求过于频繁，请稍后重试。",
        )
    if re.search(r"\btimeout\b|\btimed out\b", text):
        return ClientError(
            code="MODEL_TIMEOUT",
            message="模型响应超时，请重试。",
        )
    return ClientError(
        code="INTERNAL_ERROR",
        message="服务暂时不可用，请稍后重试。",
    )
