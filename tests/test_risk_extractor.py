import json

from learning_agent.reports.finance.risk_extractor import (
    RISK_TAXONOMY,
    build_risk_extraction_prompt,
    extract_risks,
)


class MockChunk:
    def __init__(self, chunk_id: str, text: str, page_number: int) -> None:
        self.chunk_id = chunk_id
        self.text = text
        self.page_number = page_number


class MockResponse:
    def __init__(self, content: str) -> None:
        self.content = content


class MockRiskModel:
    def __init__(self, payload) -> None:
        self.payload = payload
        self.prompt = ""

    def invoke(self, prompt: str):
        self.prompt = prompt
        return MockResponse(json.dumps(self.payload, ensure_ascii=False))


def test_risk_taxonomy_is_minimal_and_stable():
    assert set(RISK_TAXONOMY) == {"operating", "financial", "compliance", "audit"}


def test_risk_prompt_requires_strict_grounded_json_output():
    prompt = build_risk_extraction_prompt(
        [
            MockChunk(
                "chunk-1",
                "公司主要客户集中度较高，若客户需求下降将影响收入。",
                12,
            )
        ]
    )

    assert "只允许输出 JSON" in prompt
    assert "不得输出没有证据 chunk 支持的风险" in prompt
    assert '"risk_type"' in prompt
    assert "chunk-1" in prompt
    assert "第 12 页" in prompt


def test_extract_risks_returns_grounded_risk_items_from_mock_model():
    chunks = [
        MockChunk(
            "chunk-operating",
            "公司主要客户集中度较高，若客户需求下降将影响收入。",
            12,
        ),
        MockChunk(
            "chunk-financial",
            "经营活动产生的现金流量净额同比下降 45%，短期借款增加。",
            38,
        ),
    ]
    model = MockRiskModel(
        {
            "risks": [
                {
                    "risk_type": "operating",
                    "description": "主要客户集中度较高，客户需求下降可能影响收入。",
                    "severity": "medium",
                    "evidence": {
                        "chunk": "chunk-operating",
                        "page": 12,
                        "excerpt": "公司主要客户集中度较高，若客户需求下降将影响收入。",
                    },
                },
                {
                    "risk_type": "financial",
                    "description": "现金流下降且短期借款增加，存在流动性压力。",
                    "severity": "high",
                    "evidence": {
                        "chunk": "chunk-financial",
                        "page": 38,
                        "excerpt": "经营活动产生的现金流量净额同比下降 45%，短期借款增加。",
                    },
                },
            ]
        }
    )

    risks = extract_risks(chunks, model)

    assert [risk.risk_type for risk in risks] == ["operating", "financial"]
    assert risks[0].severity == "medium"
    assert risks[0].evidence.chunk == "chunk-operating"
    assert risks[0].evidence.page == 12
    assert "客户集中度" in risks[0].description
    assert "chunk-operating" in model.prompt


def test_extract_risks_discards_items_without_matching_chunk_evidence():
    chunks = [
        MockChunk(
            "chunk-audit",
            "会计师事务所出具了带强调事项段的审计报告。",
            88,
        )
    ]
    model = MockRiskModel(
        {
            "risks": [
                {
                    "risk_type": "audit",
                    "description": "审计报告存在强调事项。",
                    "severity": "medium",
                    "evidence": {
                        "chunk": "chunk-audit",
                        "page": 88,
                        "excerpt": "会计师事务所出具了带强调事项段的审计报告。",
                    },
                },
                {
                    "risk_type": "compliance",
                    "description": "公司可能存在未披露处罚。",
                    "severity": "high",
                    "evidence": {
                        "chunk": "missing-chunk",
                        "page": 90,
                        "excerpt": "未在输入 chunk 中出现的证据。",
                    },
                },
            ]
        }
    )

    risks = extract_risks(chunks, model)

    assert len(risks) == 1
    assert risks[0].risk_type == "audit"


def test_extract_risks_accepts_evidence_with_case_whitespace_and_punctuation_drift():
    chunks = [
        MockChunk(
            "chunk-market",
            "The Company faces supply-chain disruption,\n"
            "including COMPONENT shortages and logistics delays.",
            21,
        )
    ]
    model = MockRiskModel(
        {
            "risks": [
                {
                    "risk_type": "operating",
                    "description": "Supply chain disruption may delay production.",
                    "severity": "medium",
                    "evidence": {
                        "chunk": "chunk-market",
                        "page": 21,
                        "excerpt": "the company faces supply chain disruption including component shortages",
                    },
                }
            ]
        }
    )

    risks = extract_risks(chunks, model)

    assert len(risks) == 1
    assert risks[0].evidence.excerpt == (
        "The Company faces supply-chain disruption,\n"
        "including COMPONENT shortages"
    )


def test_extract_risks_discards_invalid_page_and_nonexistent_evidence_text():
    chunks = [
        MockChunk(
            "chunk-market",
            "The Company faces supply-chain disruption, including component shortages.",
            21,
        )
    ]
    model = MockRiskModel(
        {
            "risks": [
                {
                    "risk_type": "operating",
                    "description": "Wrong page should not be accepted.",
                    "severity": "medium",
                    "evidence": {
                        "chunk": "chunk-market",
                        "page": 22,
                        "excerpt": "The Company faces supply-chain disruption",
                    },
                },
                {
                    "risk_type": "financial",
                    "description": "Unrelated evidence should not be accepted.",
                    "severity": "high",
                    "evidence": {
                        "chunk": "chunk-market",
                        "page": 21,
                        "excerpt": "The Company has breached debt covenants",
                    },
                },
            ]
        }
    )

    assert extract_risks(chunks, model) == []
