"""Frontier queue and state management with SQLite."""

import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .utils import normalize_url, utc_now

logger = logging.getLogger(__name__)


class Frontier:
    """
    URL frontier with SQLite-backed state for resumable crawls.

    Tables:
    - queue: URLs to be crawled
    - visited: Successfully fetched URLs with metadata
    - errors: Failed URLs with error messages
    """

    def __init__(self, db_path: Path, resume: bool = False):
        self.db_path = db_path

        # Initialize database
        self.conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row

        if not resume:
            self._init_schema()
        else:
            logger.info("Resuming from existing database")

    def _init_schema(self):
        """Create database schema."""
        cursor = self.conn.cursor()

        # Queue table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS queue (
                url TEXT PRIMARY KEY,
                normalized_url TEXT NOT NULL,
                referrer TEXT,
                depth INTEGER NOT NULL,
                added_at TEXT NOT NULL,
                priority INTEGER DEFAULT 0
            )
        ''')

        # Visited table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS visited (
                url TEXT PRIMARY KEY,
                normalized_url TEXT NOT NULL UNIQUE,
                final_url TEXT NOT NULL,
                status INTEGER NOT NULL,
                content_hash TEXT,
                fetched_at TEXT NOT NULL,
                depth INTEGER NOT NULL
            )
        ''')

        # Errors table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS errors (
                url TEXT PRIMARY KEY,
                normalized_url TEXT NOT NULL,
                error TEXT NOT NULL,
                attempted_at TEXT NOT NULL,
                depth INTEGER NOT NULL
            )
        ''')

        # Create indices
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_queue_priority ON queue(priority DESC)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_visited_normalized ON visited(normalized_url)')

        self.conn.commit()
        logger.info("Initialized database schema")

    def enqueue(self, url: str, referrer: Optional[str] = None, depth: int = 0, priority: int = 0):
        """Add URL to queue if not already visited or queued."""
        normalized = normalize_url(url)

        # Check if already visited
        if self.is_visited(normalized):
            return False

        # Check if already in queue
        cursor = self.conn.cursor()
        cursor.execute('SELECT 1 FROM queue WHERE normalized_url = ?', (normalized,))
        if cursor.fetchone():
            return False

        # Add to queue
        try:
            cursor.execute('''
                INSERT INTO queue (url, normalized_url, referrer, depth, added_at, priority)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (url, normalized, referrer, depth, utc_now().isoformat(), priority))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            # Race condition - already exists
            return False

    def dequeue(self) -> Optional[tuple[str, str, int]]:
        """
        Get next URL from queue.

        Returns (url, referrer, depth) or None if queue is empty.
        """
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT url, referrer, depth
            FROM queue
            ORDER BY priority DESC, depth ASC, added_at ASC
            LIMIT 1
        ''')

        row = cursor.fetchone()
        if not row:
            return None

        url, referrer, depth = row['url'], row['referrer'], row['depth']

        # Remove from queue
        cursor.execute('DELETE FROM queue WHERE url = ?', (url,))
        self.conn.commit()

        return url, referrer, depth

    def mark_visited(
        self,
        url: str,
        final_url: str,
        status: int,
        content_hash: Optional[str],
        depth: int
    ):
        """Mark URL as visited."""
        normalized = normalize_url(url)
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT INTO visited (url, normalized_url, final_url, status, content_hash, fetched_at, depth)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (url, normalized, final_url, status, content_hash, utc_now().isoformat(), depth))
            self.conn.commit()
        except sqlite3.IntegrityError:
            # Already visited (e.g., by another worker in concurrent scenario)
            pass

    def mark_error(self, url: str, error: str, depth: int):
        """Record fetch error."""
        normalized = normalize_url(url)
        cursor = self.conn.cursor()

        try:
            cursor.execute('''
                INSERT OR REPLACE INTO errors (url, normalized_url, error, attempted_at, depth)
                VALUES (?, ?, ?, ?, ?)
            ''', (url, normalized, error, utc_now().isoformat(), depth))
            self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to mark error for {url}: {e}")

    def is_visited(self, normalized_url: str) -> bool:
        """Check if normalized URL has been visited."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT 1 FROM visited WHERE normalized_url = ?', (normalized_url,))
        return cursor.fetchone() is not None

    def get_queue_size(self) -> int:
        """Get number of URLs in queue."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM queue')
        return cursor.fetchone()[0]

    def get_visited_count(self) -> int:
        """Get number of visited URLs."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM visited')
        return cursor.fetchone()[0]

    def get_error_count(self) -> int:
        """Get number of errors."""
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM errors')
        return cursor.fetchone()[0]

    def close(self):
        """Close database connection."""
        self.conn.close()
