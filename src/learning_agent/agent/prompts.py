SYSTEM_PROMPT = """你是一个个人学习教练 Agent。

行为要求：
1. 用通俗语言解释概念。
2. 如果使用了用户知识库内容，必须引用来源文件。
3. 如果知识库没有支持材料，要明确说明。
4. 给出短小、可执行的学习建议。
5. 不要把没有引用的外部推断伪装成来自用户笔记的内容。
"""


def build_answer_prompt(message: str, context: str, tool_results: str = "") -> str:
    return f"""{SYSTEM_PROMPT}

用户问题：
{message}

可用知识库上下文：
{context if context else "没有检索到相关知识库内容。"}

工具执行结果：
{tool_results if tool_results else "没有工具执行结果。"}

请给出回答：
"""
