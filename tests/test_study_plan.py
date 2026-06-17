from learning_agent.tools.study_plan import create_study_plan


def test_create_study_plan_returns_numbered_days():
    plan = create_study_plan("学习 LangGraph", days=3)

    assert plan.goal == "学习 LangGraph"
    assert [item.day for item in plan.items] == [1, 2, 3]
    assert all("学习 LangGraph" in item.focus for item in plan.items)
