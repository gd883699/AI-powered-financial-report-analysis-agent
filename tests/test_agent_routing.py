from learning_agent.agent.graph import choose_tools


def test_choose_tools_for_note_question():
    assert choose_tools("根据我的 Python 笔记解释装饰器") == ["search_learning_notes"]


def test_choose_tools_for_study_plan():
    assert choose_tools("帮我制定 7 天 LangGraph 学习计划") == ["search_learning_notes", "create_study_plan"]


def test_choose_tools_for_calculation():
    assert choose_tools("计算 12 * 8") == ["calculate"]


def test_choose_tools_does_not_treat_slash_in_technical_text_as_calculation():
    assert choose_tools("Python/FastAPI 项目怎么学习") == ["search_learning_notes"]


def test_choose_tools_does_not_treat_hyphenated_text_as_calculation():
    assert choose_tools("请解释 AI-agent 是什么") == []
