from learning_agent.api.sse import format_sse


def test_format_sse_with_event_and_json_data():
    event = format_sse("delta", {"text": "hello"})

    assert event == 'event: delta\ndata: {"text":"hello"}\n\n'


def test_format_sse_escapes_multiline_string_data():
    event = format_sse("delta", {"text": "hello\nworld"})

    assert event.startswith("event: delta\n")
    assert '"hello\\nworld"' in event
    assert event.endswith("\n\n")
