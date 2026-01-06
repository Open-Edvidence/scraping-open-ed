"""Pydantic models for ERIC API scraper."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ERICRecord(BaseModel):
    """Single ERIC metadata record from API."""

    id: str = Field(..., description="ERIC ID (e.g., ED385997, EJ1324639)")
    title: str
    author: Optional[list[str]] = Field(default=None, description="List of authors")
    description: Optional[str] = Field(default=None, description="Abstract/summary")
    subject: list[str] = Field(default_factory=list, description="Subject descriptors")
    publicationtype: list[str] = Field(default_factory=list, description="Publication types")
    publicationdateyear: Optional[int] = Field(default=None, description="Publication year")
    language: Optional[list[str]] = Field(default=None, description="Language(s)")
    issn: Optional[list[str]] = Field(default=None, description="ISSN numbers")
    isbn: Optional[list[str]] = Field(default=None, description="ISBN numbers")
    publisher: Optional[str] = Field(default=None, description="Publisher information")
    peerreviewed: Optional[str] = Field(default=None, description="T or F for peer review status")

    # PDF availability (computed, not from API)
    pdf_url: Optional[str] = Field(default=None, description="Computed PDF URL")

    def compute_pdf_url(self) -> str:
        """Compute the PDF URL based on ERIC ID pattern."""
        return f"https://files.eric.ed.gov/fulltext/{self.id}.pdf"

    def model_post_init(self, __context):
        """Set pdf_url after initialization."""
        if self.pdf_url is None:
            self.pdf_url = self.compute_pdf_url()


class ERICAPIResponse(BaseModel):
    """Response wrapper from ERIC API."""

    numFound: int = Field(..., description="Total number of records matching query")
    start: int = Field(..., description="Pagination offset")
    numFoundExact: bool = Field(default=True, description="Whether numFound is exact")
    docs: list[ERICRecord] = Field(default_factory=list, description="List of records")


class ERICAPIResponseWrapper(BaseModel):
    """Top-level API response wrapper."""

    response: ERICAPIResponse


class ERICMetadataRecord(BaseModel):
    """Enhanced metadata record with fetch metadata."""

    eric_record: ERICRecord
    fetched_at: datetime
    content_hash: str = Field(..., description="SHA-256 hash of JSON content")


class PDFDownloadRecord(BaseModel):
    """Record of a PDF download attempt."""

    eric_id: str
    pdf_url: str
    status: str = Field(..., description="success, not_found, error")
    content_hash: Optional[str] = Field(default=None, description="SHA-256 hash of PDF content")
    file_path: Optional[str] = Field(default=None, description="Path to saved PDF")
    file_size: Optional[int] = Field(default=None, description="Size in bytes")
    downloaded_at: Optional[datetime] = None
    error_message: Optional[str] = None


class ERICConfig(BaseModel):
    """Configuration for ERIC scraper."""

    output_dir: str = Field(..., description="Directory for output files")
    max_records: int = Field(default=2_200_000, description="Maximum records to fetch")
    concurrency: int = Field(default=10, description="Number of concurrent workers")
    rps: float = Field(default=1.0, ge=0.1, le=100.0, description="Requests per second")
    timeout: int = Field(default=30, ge=5, le=300, description="Request timeout in seconds")
    resume: bool = Field(default=False, description="Resume from existing state")
    metadata_only: bool = Field(default=False, description="Only fetch metadata, skip PDFs")
    skip_metadata: bool = Field(default=False, description="Skip metadata, only download PDFs")
    compression_level: int = Field(default=3, ge=1, le=22, description="Zstandard compression level")
    api_endpoint: str = Field(default="https://api.ies.ed.gov/eric/", description="ERIC API base URL")
    rows_per_page: int = Field(default=100, ge=1, le=100, description="Records per API request")
    max_retries: int = Field(default=3, ge=1, le=10, description="Maximum retry attempts")
    verbose: bool = Field(default=False, description="Enable verbose logging")


class ERICStats(BaseModel):
    """Statistics for ERIC scraper run."""

    total_metadata: int = 0
    pdfs_queued: int = 0
    pdfs_downloaded: int = 0
    pdfs_not_found: int = 0
    pdfs_error: int = 0
    errors: int = 0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    @property
    def pdfs_attempted(self) -> int:
        """Total PDFs attempted."""
        return self.pdfs_downloaded + self.pdfs_not_found + self.pdfs_error

    @property
    def pdf_success_rate(self) -> float:
        """Success rate for PDF downloads."""
        if self.pdfs_attempted == 0:
            return 0.0
        return self.pdfs_downloaded / self.pdfs_attempted
