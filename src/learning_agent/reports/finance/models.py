from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class Company(BaseModel):
    company_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    ticker: str | None = None
    exchange: str | None = None


class Report(BaseModel):
    report_id: str = Field(min_length=1)
    company: Company
    report_type: Literal["annual", "quarterly"]
    fiscal_year: int
    title: str = Field(min_length=1)
    source_file: str = Field(min_length=1)


class Page(BaseModel):
    page_id: str = Field(min_length=1)
    report_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    text: str


class Chapter(BaseModel):
    chapter_id: str = Field(min_length=1)
    report_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    start_page: int = Field(ge=1)
    end_page: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def end_page_must_not_precede_start_page(self) -> Chapter:
        if self.end_page is not None and self.end_page < self.start_page:
            raise ValueError("end_page must be greater than or equal to start_page")
        return self


class Chunk(BaseModel):
    chunk_id: str = Field(min_length=1)
    report_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    page_start: int = Field(ge=1)
    page_end: int = Field(ge=1)
    chapter_id: str | None = None

    @model_validator(mode="after")
    def page_end_must_not_precede_page_start(self) -> Chunk:
        if self.page_end < self.page_start:
            raise ValueError("page_end must be greater than or equal to page_start")
        return self


class Citation(BaseModel):
    report_id: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    chunk_id: str | None = None
    excerpt: str = Field(min_length=1)


RiskType = Literal["operating", "financial", "compliance", "audit"]
RiskSeverity = Literal["low", "medium", "high"]


class RiskEvidence(BaseModel):
    chunk: str = Field(min_length=1)
    page: int = Field(ge=1)
    excerpt: str = Field(min_length=1)


class RiskItem(BaseModel):
    risk_type: RiskType
    description: str = Field(min_length=1)
    severity: RiskSeverity
    evidence: RiskEvidence


class Metric(BaseModel):
    metric_id: str = Field(min_length=1)
    report_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    value: Decimal
    unit: str | None = None
    currency: str | None = None
    citation: Citation


class FinancialMetric(BaseModel):
    name: str = Field(min_length=1)
    value: Decimal
    period: str = Field(min_length=1)
    source_page: int = Field(ge=1)
    source_chunk_id: str = Field(min_length=1)


class Risk(BaseModel):
    risk_id: str = Field(min_length=1)
    report_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    level: RiskSeverity
    description: str = Field(min_length=1)
    citation: Citation
