"""Utility functions for hashing, URL normalization, and text processing."""

import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse


def normalize_url(url: str) -> str:
    """
    Normalize URL for deduplication.

    - Strip fragments
    - Keep query parameters
    - Lowercase scheme and netloc
    - Remove default ports
    - Sort query parameters for canonical form
    """
    parsed = urlparse(url)

    # Lowercase scheme and netloc
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()

    # Remove default ports
    if ':80' in netloc and scheme == 'http':
        netloc = netloc.replace(':80', '')
    if ':443' in netloc and scheme == 'https':
        netloc = netloc.replace(':443', '')

    # Sort query parameters for canonical form
    if parsed.query:
        params = parse_qs(parsed.query, keep_blank_values=True)
        sorted_params = sorted(params.items())
        query = urlencode(sorted_params, doseq=True)
    else:
        query = ''

    # Normalize path (remove trailing slash unless root)
    path = parsed.path
    if path != '/' and path.endswith('/'):
        path = path.rstrip('/')

    # Reconstruct without fragment
    normalized = urlunparse((
        scheme,
        netloc,
        path or '/',
        parsed.params,
        query,
        ''  # no fragment
    ))

    return normalized


def compute_content_hash(content: bytes) -> str:
    """Compute SHA-256 hash of content."""
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def extract_hash_prefix(content_hash: str, prefix_len: int = 2) -> str:
    """Extract prefix from hash for directory sharding."""
    # Remove 'sha256:' prefix
    hash_part = content_hash.split(':', 1)[1] if ':' in content_hash else content_hash
    return hash_part[:prefix_len]


def clean_text(text: str) -> str:
    """Clean whitespace from extracted text."""
    # Collapse multiple whitespace to single space
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def utc_now() -> datetime:
    """Get current UTC datetime."""
    return datetime.now(timezone.utc)


def is_binary_url(url: str) -> bool:
    """Check if URL likely points to binary content."""
    binary_extensions = {
        '.pdf', '.zip', '.tar', '.gz', '.bz2', '.xz', '.7z',
        '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
        '.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp',
        '.mp3', '.mp4', '.avi', '.mov', '.wmv',
        '.exe', '.dmg', '.deb', '.rpm',
    }
    url_lower = url.lower()
    return any(url_lower.endswith(ext) for ext in binary_extensions)


def get_domain(url: str) -> str:
    """Extract domain from URL."""
    parsed = urlparse(url)
    return parsed.netloc.lower()
