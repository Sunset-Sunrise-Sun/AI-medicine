"""Pydantic request/response models for the public API.

The per-module payloads stay plain ``dict`` on purpose: their shape is the
frozen contract in ``src/common/contract.py`` (docs/INTERFACE_CONTRACT.md) and
must not be redefined here.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class SampleItem(BaseModel):
    sample_id: str
    display_name: str
    description: str


class SampleGroup(BaseModel):
    ready: bool
    status: str = Field(description="ready | not_ready")
    message: str | None = None
    samples: list[SampleItem] = Field(default_factory=list)


class SamplesResponse(BaseModel):
    eeg: SampleGroup
    voice: SampleGroup


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    time_utc: str
    modules: dict[str, dict]


class AnalyzeRequest(BaseModel):
    eeg_sample_id: str = Field(min_length=1, description="例如 EEG-01")
    voice_sample_id: str | None = Field(
        default=None, description="语音资源就绪后使用；当前可为空"
    )


class AnalyzeResponse(BaseModel):
    overall_status: str = Field(description="complete | partial | failed")
    analyzed_at: str
    eeg: dict
    voice: dict
    analysis: dict = Field(
        default_factory=dict,
        description="研究性分析：模型摘要、特征贡献观察、假设性配对说明与局限性",
    )
