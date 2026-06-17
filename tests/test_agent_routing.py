from learning_agent.agent.graph import choose_tools


def test_choose_tools_for_note_question():
    assert choose_tools("根据我的 Python 笔记解释装饰器") == ["search_learning_notes"]


def test_choose_tools_for_study_plan():
    assert choose_tools("帮我制定 7 天 LangGraph 学习计划") == ["search_learning_notes", "create_study_plan"]


def test_choose_tools_for_calculation():
    assert choose_tools("计算 12 * 8") == ["calculate"]
