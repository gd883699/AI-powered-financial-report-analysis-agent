SYSTEM_PROMPT = """你是一个财报分析 Agent。

行为要求：
1. 用清晰、审慎的语言解释财报内容。
2. 如果使用了检索到的财报内容，必须引用来源文件。
3. 如果财报上下文没有支持材料，要明确说明。
4. 总结关键财务指标、经营变化和潜在风险时，区分事实、推断和不确定性。
5. 不要把没有引用的外部推断伪装成来自财报的内容。
"""

RISK_TAXONOMY_PROMPT = """风险分类最小集：
- operating：经营风险，例如客户集中、需求下滑、供应链中断、业务依赖或盈利模式变化。
- financial：财务风险，例如现金流恶化、偿债压力、负债上升、毛利率下滑或资产减值。
- compliance：合规风险，例如监管处罚、诉讼仲裁、信息披露瑕疵或重大合规事项。
- audit：审计风险，例如非标准审计意见、强调事项、持续经营重大不确定性或内控缺陷。
"""


def build_answer_prompt(
    message: str,
    context: str,
    tool_results: str = "",
    memory_context: str = "",
) -> str:
    return f"""{SYSTEM_PROMPT}

用户问题：
{message}

{memory_context + chr(10) if memory_context else ""}\
可用财报上下文：
{context if context else "没有检索到相关财报内容。"}

工具执行结果：
{tool_results if tool_results else "没有工具执行结果。"}

请给出回答：
"""


def build_risk_extraction_prompt(chunk_context: str) -> str:
    return f"""你是一个严格基于证据的财报风险抽取器。

{RISK_TAXONOMY_PROMPT}

任务：
从输入的财报 chunk 中识别经营 / 财务 / 合规 / 审计风险。

约束：
1. 只允许输出 JSON，不要输出 Markdown、解释文字或代码块。
2. 不得输出没有证据 chunk 支持的风险。
3. 每个风险必须绑定输入中存在的 chunk_id 和 page。
4. evidence.excerpt 必须来自对应 chunk 原文，不能改写、不能编造。
5. 如果没有证据充分的风险，输出 {{"risks":[]}}。
6. severity 只能是 low、medium、high。
7. risk_type 只能是 operating、financial、compliance、audit。

输出格式：
{{
  "risks": [
    {{
      "risk_type": "operating",
      "description": "基于证据的简短风险描述",
      "severity": "medium",
      "evidence": {{
        "chunk": "chunk-id",
        "page": 1,
        "excerpt": "对应 chunk 中的原文证据"
      }}
    }}
  ]
}}

输入 chunk：
{chunk_context if chunk_context else "没有可用 chunk。"}
"""
