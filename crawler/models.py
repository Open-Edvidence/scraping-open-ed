"""Pydantic models for crawler metadata and storage."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl


class RISDetectorResult(BaseModel):
    """Result from RIS page detection heuristics."""

    matched_rules: list[str] = Field(default_factory=list)
    score: float = Field(ge=0.0, le=1.0)
    standards_version_hint: str = "unknown"


class PageRecord(BaseModel):
    """JSONL record for each fetched page."""

    url: str
    final_url: str
    status: int
    fetched_at: datetime
    content_type: str
    content_hash: str
    bytes: int
    title: Optional[str] = None
    text_len: int
    is_ris: bool
    ris_detector: RISDetectorResult
    referrer: Optional[str] = None
    depth: int
    robots_allowed: bool
    error: Optional[str] = None


class CrawlConfig(BaseModel):
    """Configuration for crawler run."""

    seeds: list[str]
    output_dir: str
    site_filter: list[str] = Field(default_factory=list)
    include_pattern: Optional[str] = None
    exclude_pattern: Optional[str] = None
    max_pages: int = 50000
    concurrency: int = 8
    rps: float = 1.0
    timeout: int = 20
    resume: bool = False
    use_playwright: bool = False
    dry_run: bool = False
    ris_only: bool = False
    cache_ttl: int = 604800  # 7 days in seconds
