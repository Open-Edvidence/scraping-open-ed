"""SQLite-backed state management for resumable ERIC downloads."""

import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .models import ERICRecord, ERICStats

logger = logging.getLogger(__name__)


def utc_now() -> datetime:
    """Get current UTC datetime."""
    return datetime.now(timezone.utc)


class ERICStateManager:
    """
    State management with SQLite for ERIC scraper.

    Tables:
    - metadata: All fetched ERIC records with metadata
    - pdf_queue: PDFs to be downloaded
    - pdf_downloads: Successfully downloaded PDFs
    - errors: Failed operations
    - config: Scraper configuration and run metadata
    """

    def __init__(self, db_path: Path, resume: bool = False):
        """
        Initialize state manager.

        Args:
            db_path: Path to SQLite database
            resume: If True, resume from existing database
        """
        self.db_path = db_path

        # Initialize database
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

        if not resume:
            self._init_schema()
        else:
            logger.info(f"Resuming from existing database: {db_path}")

    def _init_schema(self):
        """Create database schema."""
        cursor = self.conn.cursor()

        # Metadata records table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metadata (
                eric_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                fetched_at TEXT NOT NULL
            )
        ''')

        # PDF download queue
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pdf_queue (
                eric_id TEXT PRIMARY KEY,
                pdf_url TEXT NOT NULL,
                priority INTEGER DEFAULT 0,
                added_at TEXT NOT NULL
            )
        ''')

        # Downloaded PDFs tracking
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pdf_downloads (
                eric_id TEXT PRIMARY KEY,
                pdf_url TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                status TEXT NOT NULL,
                downloaded_at TEXT NOT NULL,
                error_message TEXT
            )
        ''')

        # Errors
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS errors (
                eric_id TEXT NOT NULL,
                error_type TEXT NOT NULL,
                error_message TEXT NOT NULL,
                attempted_at TEXT NOT NULL,
                PRIMARY KEY (eric_id, error_type)
            )
        ''')

        # Config/run metadata
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')

        # Create indices for performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pdf_queue_priority ON pdf_queue(priority DESC)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pdf_downloads_status ON pdf_downloads(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_errors_type ON errors(error_type)')

        self.conn.commit()
        logger.info("Initialized database schema")

    def save_metadata(self, record: ERICRecord, content_hash: str):
        """
        Save metadata record.

        Args:
            record: ERIC record
            content_hash: SHA-256 hash of JSON content
        """
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO metadata (eric_id, title, metadata_json, content_hash, fetched_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                record.id,
                record.title,
                record.model_dump_json(),
                content_hash,
                utc_now().isoformat()
            ))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to save metadata for {record.id}: {e}")
            raise

    def is_metadata_fetched(self, eric_id: str) -> bool:
        """Check if metadata has been fetched."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT 1 FROM metadata WHERE eric_id = ?', (eric_id,))
        return cursor.fetchone() is not None

    def enqueue_pdf(self, eric_id: str, pdf_url: str, priority: int = 0):
        """
        Add PDF to download queue.

        Args:
            eric_id: ERIC ID
            pdf_url: PDF download URL
            priority: Queue priority (higher = sooner)
        """
        cursor = self.conn.cursor()

        # Check if already downloaded or in queue
        cursor.execute('SELECT 1 FROM pdf_downloads WHERE eric_id = ?', (eric_id,))
        if cursor.fetchone():
            return  # Already downloaded

        cursor.execute('SELECT 1 FROM pdf_queue WHERE eric_id = ?', (eric_id,))
        if cursor.fetchone():
            return  # Already in queue

        try:
            cursor.execute('''
                INSERT INTO pdf_queue (eric_id, pdf_url, priority, added_at)
                VALUES (?, ?, ?, ?)
            ''', (eric_id, pdf_url, priority, utc_now().isoformat()))
            self.conn.commit()
        except sqlite3.IntegrityError:
            # Race condition - already exists
            pass

    def dequeue_pdf(self) -> Optional[tuple[str, str]]:
        """
        Get next PDF from download queue.

        Returns:
            (eric_id, pdf_url) or None if queue is empty
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT eric_id, pdf_url
            FROM pdf_queue
            ORDER BY priority DESC, added_at ASC
            LIMIT 1
        ''')

        row = cursor.fetchone()
        if not row:
            return None

        eric_id, pdf_url = row['eric_id'], row['pdf_url']

        # Remove from queue
        cursor.execute('DELETE FROM pdf_queue WHERE eric_id = ?', (eric_id,))
        self.conn.commit()

        return eric_id, pdf_url

    def mark_pdf_downloaded(
        self,
        eric_id: str,
        pdf_url: str,
        content_hash: str,
        file_path: str,
        file_size: int
    ):
        """
        Mark PDF as successfully downloaded.

        Args:
            eric_id: ERIC ID
            pdf_url: PDF download URL
            content_hash: SHA-256 hash of PDF content
            file_path: Path to saved PDF file
            file_size: Size in bytes
        """
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO pdf_downloads
                (eric_id, pdf_url, content_hash, file_path, file_size, status, downloaded_at, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                eric_id,
                pdf_url,
                content_hash,
                file_path,
                file_size,
                'success',
                utc_now().isoformat(),
                None
            ))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to mark PDF downloaded for {eric_id}: {e}")
            raise

    def mark_pdf_not_found(self, eric_id: str, pdf_url: str):
        """Mark PDF as not available (404)."""
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO pdf_downloads
                (eric_id, pdf_url, content_hash, file_path, file_size, status, downloaded_at, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                eric_id,
                pdf_url,
                '',
                '',
                0,
                'not_found',
                utc_now().isoformat(),
                'PDF does not exist (404)'
            ))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to mark PDF not found for {eric_id}: {e}")

    def mark_pdf_error(self, eric_id: str, pdf_url: str, error_message: str):
        """Mark PDF download as failed with error."""
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO pdf_downloads
                (eric_id, pdf_url, content_hash, file_path, file_size, status, downloaded_at, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                eric_id,
                pdf_url,
                '',
                '',
                0,
                'error',
                utc_now().isoformat(),
                error_message
            ))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to mark PDF error for {eric_id}: {e}")

    def mark_error(self, eric_id: str, error_type: str, error_message: str):
        """
        Record an error.

        Args:
            eric_id: ERIC ID
            error_type: Type of error (metadata, pdf_download, etc.)
            error_message: Error message
        """
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO errors (eric_id, error_type, error_message, attempted_at)
                VALUES (?, ?, ?, ?)
            ''', (eric_id, error_type, error_message, utc_now().isoformat()))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to record error for {eric_id}: {e}")

    def get_metadata_count(self) -> int:
        """Get total number of metadata records."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM metadata')
        return cursor.fetchone()[0]

    def get_pdf_queue_size(self) -> int:
        """Get number of PDFs in queue."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM pdf_queue')
        return cursor.fetchone()[0]

    def get_pdf_downloads_count(self, status: Optional[str] = None) -> int:
        """Get number of PDF downloads by status."""
        cursor = self.conn.cursor()
        if status:
            cursor.execute('SELECT COUNT(*) FROM pdf_downloads WHERE status = ?', (status,))
        else:
            cursor.execute('SELECT COUNT(*) FROM pdf_downloads')
        return cursor.fetchone()[0]

    def get_error_count(self) -> int:
        """Get number of errors."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM errors')
        return cursor.fetchone()[0]

    def get_stats(self) -> ERICStats:
        """Get comprehensive statistics."""
        return ERICStats(
            total_metadata=self.get_metadata_count(),
            pdfs_queued=self.get_pdf_queue_size(),
            pdfs_downloaded=self.get_pdf_downloads_count('success'),
            pdfs_not_found=self.get_pdf_downloads_count('not_found'),
            pdfs_error=self.get_pdf_downloads_count('error'),
            errors=self.get_error_count(),
        )

    def set_config(self, key: str, value: str):
        """Set configuration value."""
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO config (key, value, updated_at)
            VALUES (?, ?, ?)
        ''', (key, value, utc_now().isoformat()))
        self.conn.commit()

    def get_config(self, key: str) -> Optional[str]:
        """Get configuration value."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT value FROM config WHERE key = ?', (key,))
        row = cursor.fetchone()
        return row['value'] if row else None

    def close(self):
        """Close database connection."""
        self.conn.close()
