from learning_agent.api.errors import ClientError, map_exception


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
