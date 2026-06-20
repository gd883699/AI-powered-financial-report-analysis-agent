import pytest

from learning_agent.api.errors import ClientError, map_exception


class FakeHttpError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def test_map_exception_hides_internal_message():
    error = map_exception(RuntimeError("secret authorization header"))

    assert error == ClientError(
        code="INTERNAL_ERROR",
        message="服务暂时不可用，请稍后重试。",
    )
    assert "secret" not in error.message


def test_map_exception_identifies_authentication_failure():
    error = map_exception(Exception("Error code: 401 invalid api key"))

    assert error.code == "MODEL_AUTH_FAILED"
    assert "API Key" in error.message


def test_map_exception_identifies_rate_limit():
    error = map_exception(Exception("Error code: 429 rate limit exceeded"))

    assert error == ClientError(
        code="MODEL_RATE_LIMITED",
        message="模型请求过于频繁，请稍后重试。",
    )


def test_map_exception_identifies_timeout():
    error = map_exception(TimeoutError("request timed out"))

    assert error == ClientError(
        code="MODEL_TIMEOUT",
        message="模型响应超时，请重试。",
    )


@pytest.mark.parametrize("message", ["Error code: 4012", "Error code: 4290", "timeout_policy"])
def test_map_exception_avoids_partial_text_matches(message: str):
    error = map_exception(Exception(message))

    assert error == ClientError(
        code="INTERNAL_ERROR",
        message="服务暂时不可用，请稍后重试。",
    )


@pytest.mark.parametrize("message", ["Unauthorized", "invalid x-api-key"])
def test_map_exception_identifies_common_authentication_messages(message: str):
    assert map_exception(Exception(message)).code == "MODEL_AUTH_FAILED"


def test_map_exception_identifies_too_many_requests():
    assert map_exception(Exception("Too Many Requests")).code == "MODEL_RATE_LIMITED"


@pytest.mark.parametrize(
    ("status_code", "expected_code"),
    [(401, "MODEL_AUTH_FAILED"), (429, "MODEL_RATE_LIMITED")],
)
def test_map_exception_uses_exact_http_status_code(status_code: int, expected_code: str):
    error = map_exception(FakeHttpError(status_code, "provider request failed"))

    assert error.code == expected_code


def test_map_exception_does_not_fall_back_when_http_status_is_non_target():
    error = map_exception(FakeHttpError(500, "upstream mentioned 401"))

    assert error == ClientError(
        code="INTERNAL_ERROR",
        message="服务暂时不可用，请稍后重试。",
    )
