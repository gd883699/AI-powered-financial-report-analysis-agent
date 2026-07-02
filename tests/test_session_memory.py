from learning_agent.agent.memory import (
    DisabledSessionMemory,
    InMemorySessionMemory,
    RedisSessionMemory,
    build_intermediate_reasoning_summary,
)


def test_in_memory_session_memory_persists_history_and_reasoning_summary():
    memory = InMemorySessionMemory()

    memory.append_turn(
        "session-1",
        user_message="第一问",
        assistant_message="第一答",
        intermediate_reasoning_summary="reading -> research -> verification",
    )

    snapshot = memory.load("session-1")

    assert [message.model_dump() for message in snapshot.chat_history] == [
        {"role": "user", "content": "第一问"},
        {"role": "assistant", "content": "第一答"},
    ]
    assert snapshot.intermediate_reasoning_summary == "reading -> research -> verification"


def test_disabled_session_memory_is_stateless():
    memory = DisabledSessionMemory()

    memory.append_turn(
        "session-1",
        user_message="第一问",
        assistant_message="第一答",
        intermediate_reasoning_summary="summary",
    )

    snapshot = memory.load("session-1")

    assert snapshot.chat_history == []
    assert snapshot.intermediate_reasoning_summary == ""


def test_redis_session_memory_stores_snapshot_as_json():
    class FakeRedis:
        def __init__(self):
            self.values = {}

        def get(self, key):
            return self.values.get(key)

        def set(self, key, value):
            self.values[key] = value

    client = FakeRedis()
    memory = RedisSessionMemory(client, key_prefix="test")

    memory.append_turn(
        "session-1",
        user_message="第一问",
        assistant_message="第一答",
        intermediate_reasoning_summary="summary",
    )
    snapshot = memory.load("session-1")

    assert "test:session:session-1" in client.values
    assert [message.model_dump() for message in snapshot.chat_history] == [
        {"role": "user", "content": "第一问"},
        {"role": "assistant", "content": "第一答"},
    ]
    assert snapshot.intermediate_reasoning_summary == "summary"


def test_build_intermediate_reasoning_summary_captures_agent_state():
    summary = build_intermediate_reasoning_summary(
        {
            "stage_trace": ["reading", "research", "verification"],
            "tools_used": ["search_learning_notes"],
            "verification_status": "supported",
            "unsupported_claims": [],
        }
    )

    assert summary == "stages: reading -> research -> verification; tools: search_learning_notes; verification: supported"
