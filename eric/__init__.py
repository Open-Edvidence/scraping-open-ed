"""ERIC API Scraper - Download metadata and PDFs from ERIC database."""

__version__ = "1.0.0"

from .api_client import ERICAPIClient
from .main import ERICScraper
from .models import ERICConfig, ERICRecord, ERICStats
from .pdf_downloader import PDFDownloader
from .state_manager import ERICStateManager
from .storage import ERICStorage

__all__ = [
    "ERICAPIClient",
    "ERICScraper",
    "ERICConfig",
    "ERICRecord",
    "ERICStats",
    "PDFDownloader",
    "ERICStateManager",
    "ERICStorage",
]
