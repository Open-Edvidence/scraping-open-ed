"""Storage for ERIC metadata (JSONL) and PDFs (content-addressable)."""

import hashlib
import json
import logging
from pathlib import Path
from typing import Optional

import zstandard as zstd

from .models import ERICRecord, ERICMetadataRecord

logger = logging.getLogger(__name__)


def compute_content_hash(content: bytes) -> str:
    """Compute SHA-256 hash of content."""
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def extract_hash_prefix(content_hash: str, prefix_len: int = 2) -> str:
    """Extract prefix from hash for directory sharding."""
    # Remove 'sha256:' prefix
    hash_part = content_hash.split(':', 1)[1] if ':' in content_hash else content_hash
    return hash_part[:prefix_len]


class ERICStorage:
    """Handles compressed metadata (JSONL) and PDFs (content-addressable)."""

    def __init__(self, output_dir: str, compression_level: int = 3):
        """
        Initialize storage.

        Args:
            output_dir: Base output directory
            compression_level: Zstandard compression level (1-22)
        """
        self.output_dir = Path(output_dir)
        self.metadata_dir = self.output_dir / "metadata"
        self.pdf_dir = self.output_dir / "pdfs"
        self.state_dir = self.output_dir / "state"
        self.logs_dir = self.output_dir / "logs"

        # Create directories
        for d in [self.metadata_dir, self.pdf_dir, self.state_dir, self.logs_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # Create by_id subdirectory for symbolic links
        self.pdf_by_id_dir = self.pdf_dir / "by_id"
        self.pdf_by_id_dir.mkdir(exist_ok=True)

        # JSONL file path
        self.metadata_jsonl_path = self.metadata_dir / "eric_records.jsonl.zst"

        self.compression_level = compression_level

    def append_metadata_record(self, record: ERICRecord, content_hash: str):
        """
        Append metadata record to compressed JSONL.

        Args:
            record: ERIC record
            content_hash: SHA-256 hash of JSON content
        """
        # Create metadata record with fetch timestamp
        from datetime import datetime, timezone
        metadata_record = ERICMetadataRecord(
            eric_record=record,
            fetched_at=datetime.now(timezone.utc),
            content_hash=content_hash,
        )

        # Serialize to JSON
        json_line = metadata_record.model_dump_json() + '\n'
        json_bytes = json_line.encode('utf-8')

        # Compress and append
        compressor = zstd.ZstdCompressor(level=self.compression_level)
        compressed = compressor.compress(json_bytes)

        with open(self.metadata_jsonl_path, 'ab') as f:
            f.write(compressed)

        logger.debug(f"Appended metadata for {record.id} ({len(compressed)} bytes)")

    def write_pdf(self, content: bytes, eric_id: str) -> Path:
        """
        Write PDF to content-addressable storage with sharding.

        Storage structure:
          pdfs/ab/cd/abcd123...789.pdf.zst  (content-addressable by hash)
          pdfs/by_id/ED123456.pdf.zst -> ../../ab/cd/abcd...789.pdf.zst (symlink)

        Args:
            content: PDF file content (bytes)
            eric_id: ERIC ID (e.g., "ED385997")

        Returns:
            Path to saved PDF file
        """
        # Compute content hash
        content_hash = compute_content_hash(content)
        prefix = extract_hash_prefix(content_hash, prefix_len=2)
        hash_value = content_hash.split(':', 1)[1]

        # Create sharded subdirectory (e.g., pdfs/ab/cd/)
        subdir = self.pdf_dir / prefix[:2] / prefix[2:4] if len(prefix) >= 4 else self.pdf_dir / prefix
        subdir.mkdir(parents=True, exist_ok=True)

        # Write compressed PDF
        filepath = subdir / f"{hash_value}.pdf.zst"

        if not filepath.exists():
            compressor = zstd.ZstdCompressor(level=self.compression_level)
            compressed = compressor.compress(content)

            with open(filepath, 'wb') as f:
                f.write(compressed)

            logger.debug(
                f"Wrote PDF for {eric_id}: {filepath} "
                f"({len(content):,} bytes → {len(compressed):,} bytes compressed)"
            )
        else:
            logger.debug(f"PDF already exists for {eric_id}: {filepath}")

        # Create symbolic link by ERIC ID for easy lookup
        symlink_path = self.pdf_by_id_dir / f"{eric_id}.pdf.zst"

        if not symlink_path.exists():
            # Compute relative path from by_id/ to actual file
            # e.g., ../../ab/cd/abcd...789.pdf.zst
            if len(prefix) >= 4:
                relative_target = Path("../..") / prefix[:2] / prefix[2:4] / f"{hash_value}.pdf.zst"
            else:
                relative_target = Path("..") / prefix / f"{hash_value}.pdf.zst"

            try:
                symlink_path.symlink_to(relative_target)
                logger.debug(f"Created symlink: {symlink_path} -> {relative_target}")
            except FileExistsError:
                # Race condition - symlink already created
                pass
            except Exception as e:
                logger.warning(f"Failed to create symlink for {eric_id}: {e}")

        return filepath

    def read_pdf(self, eric_id: str) -> Optional[bytes]:
        """
        Read and decompress PDF by ERIC ID.

        Args:
            eric_id: ERIC ID (e.g., "ED385997")

        Returns:
            Decompressed PDF content or None if not found
        """
        # Try to read via symlink
        symlink_path = self.pdf_by_id_dir / f"{eric_id}.pdf.zst"

        if not symlink_path.exists():
            logger.debug(f"PDF not found for {eric_id}")
            return None

        try:
            with open(symlink_path, 'rb') as f:
                compressed = f.read()

            decompressor = zstd.ZstdDecompressor()
            content = decompressor.decompress(compressed)
            return content
        except Exception as e:
            logger.error(f"Failed to read PDF for {eric_id}: {e}")
            return None

    def iter_metadata_records(self):
        """Iterate over all metadata records in JSONL index."""
        if not self.metadata_jsonl_path.exists():
            logger.warning(f"Metadata JSONL not found: {self.metadata_jsonl_path}")
            return

        try:
            with open(self.metadata_jsonl_path, 'rb') as f:
                compressed_data = f.read()

            if not compressed_data:
                return

            decompressor = zstd.ZstdDecompressor()
            decompressed = decompressor.decompress(compressed_data)

            for line in decompressed.decode('utf-8').splitlines():
                if line.strip():
                    yield ERICMetadataRecord.model_validate_json(line)
        except Exception as e:
            logger.error(f"Failed to read metadata JSONL: {e}")

    def get_db_path(self) -> Path:
        """Get path to SQLite database."""
        return self.state_dir / "eric.sqlite"

    def get_log_path(self) -> Path:
        """Get path to log file."""
        return self.logs_dir / "eric_scraper.log"

    def get_metadata_size(self) -> int:
        """Get size of metadata JSONL file in bytes."""
        if self.metadata_jsonl_path.exists():
            return self.metadata_jsonl_path.stat().st_size
        return 0

    def get_pdf_count(self) -> int:
        """Get approximate count of PDFs by counting symlinks."""
        if not self.pdf_by_id_dir.exists():
            return 0
        return sum(1 for _ in self.pdf_by_id_dir.glob("*.pdf.zst"))

    def get_total_pdf_size(self) -> int:
        """Get total size of all PDFs in bytes (compressed)."""
        total_size = 0
        for pdf_path in self.pdf_dir.rglob("*.pdf.zst"):
            # Skip symlinks
            if not pdf_path.is_symlink():
                total_size += pdf_path.stat().st_size
        return total_size
