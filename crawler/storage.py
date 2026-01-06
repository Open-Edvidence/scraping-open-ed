"""Storage for HTML files and JSONL index."""

import json
import logging
from pathlib import Path
from typing import Optional

import zstandard as zstd

from .models import PageRecord
from .utils import compute_content_hash, extract_hash_prefix

logger = logging.getLogger(__name__)


class Storage:
    """Handles writing/reading compressed HTML and JSONL index."""

    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.html_dir = self.output_dir / "html"
        self.index_dir = self.output_dir / "index"
        self.state_dir = self.output_dir / "state"
        self.logs_dir = self.output_dir / "logs"

        # Create directories
        self.html_dir.mkdir(parents=True, exist_ok=True)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        # JSONL file paths
        self.pages_jsonl_path = self.index_dir / "pages.jsonl.zst"

        # Compression level
        self.compression_level = 3

    def write_html(self, content: bytes, content_hash: str) -> Path:
        """
        Write compressed HTML to disk.

        Returns path to written file.
        """
        # Extract hash for sharding
        prefix = extract_hash_prefix(content_hash)
        hash_value = content_hash.split(':', 1)[1]

        # Create subdirectory
        subdir = self.html_dir / prefix
        subdir.mkdir(exist_ok=True)

        # Write compressed content
        filepath = subdir / f"{hash_value}.html.zst"

        if not filepath.exists():
            compressor = zstd.ZstdCompressor(level=self.compression_level)
            compressed = compressor.compress(content)

            with open(filepath, 'wb') as f:
                f.write(compressed)

            logger.debug(f"Wrote HTML: {filepath} ({len(compressed)} bytes compressed)")

        return filepath

    def read_html(self, content_hash: str) -> Optional[bytes]:
        """Read and decompress HTML from disk."""
        prefix = extract_hash_prefix(content_hash)
        hash_value = content_hash.split(':', 1)[1]

        filepath = self.html_dir / prefix / f"{hash_value}.html.zst"

        if not filepath.exists():
            return None

        try:
            with open(filepath, 'rb') as f:
                compressed = f.read()

            decompressor = zstd.ZstdDecompressor()
            content = decompressor.decompress(compressed)
            return content
        except Exception as e:
            logger.error(f"Failed to read HTML {filepath}: {e}")
            return None

    def append_page_record(self, record: PageRecord):
        """Append page record to compressed JSONL index."""
        # Serialize to JSON
        json_line = record.model_dump_json() + '\n'
        json_bytes = json_line.encode('utf-8')

        # Append compressed
        compressor = zstd.ZstdCompressor(level=self.compression_level)
        compressed = compressor.compress(json_bytes)

        with open(self.pages_jsonl_path, 'ab') as f:
            f.write(compressed)

    def iter_page_records(self):
        """Iterate over all page records in index."""
        if not self.pages_jsonl_path.exists():
            return

        with open(self.pages_jsonl_path, 'rb') as f:
            compressed_data = f.read()

        if not compressed_data:
            return

        decompressor = zstd.ZstdDecompressor()
        decompressed = decompressor.decompress(compressed_data)

        for line in decompressed.decode('utf-8').splitlines():
            if line.strip():
                yield PageRecord.model_validate_json(line)

    def get_log_path(self) -> Path:
        """Get path to crawler log file."""
        return self.logs_dir / "crawl.log"

    def get_db_path(self) -> Path:
        """Get path to SQLite database."""
        return self.state_dir / "crawl.sqlite"
