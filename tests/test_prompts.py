from learning_agent.agent.prompts import SYSTEM_PROMPT, build_answer_prompt


def test_system_prompt_uses_financial_report_analysis_role():
    assert "财报分析" in SYSTEM_PROMPT
    assert "个人学习教练" not in SYSTEM_PROMPT
    assert "用户笔记" not in SYSTEM_PROMPT


def test_answer_prompt_labels_context_as_financial_report_context():
    prompt = build_answer_prompt("总结现金流风险", "", "")

    assert "可用财报上下文" in prompt
    assert "没有检索到相关财报内容。" in prompt
    assert "可用知识库上下文" not in prompt
