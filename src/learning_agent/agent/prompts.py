SYSTEM_PROMPT = """你是一个财报分析 Agent。

行为要求：
1. 用清晰、审慎的语言解释财报内容。
2. 如果使用了检索到的财报内容，必须引用来源文件。
3. 如果财报上下文没有支持材料，要明确说明。
4. 总结关键财务指标、经营变化和潜在风险时，区分事实、推断和不确定性。
5. 不要把没有引用的外部推断伪装成来自财报的内容。
"""


def build_answer_prompt(message: str, context: str, tool_results: str = "") -> str:
    return f"""{SYSTEM_PROMPT}

用户问题：
{message}

可用财报上下文：
{context if context else "没有检索到相关财报内容。"}

工具执行结果：
{tool_results if tool_results else "没有工具执行结果。"}

请给出回答：
"""
