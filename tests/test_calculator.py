import pytest

from learning_agent.tools.calculator import calculate


def test_calculate_simple_expression():
    assert calculate("2 + 3 * 4") == "14"


def test_calculate_rejects_function_calls():
    with pytest.raises(ValueError, match="Unsupported expression"):
        calculate("__import__('os').system('pwd')")
