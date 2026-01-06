"""Async PDF downloader with retry logic and validation."""

import asyncio
import logging
from typing import Optional

import httpx

from .state_manager import ERICStateManager
from .storage import ERICStorage, compute_content_hash

logger = logging.getLogger(__name__)


class PDFDownloader:
    """Async PDF downloader with worker pattern and retry logic."""

    def __init__(
        self,
        storage: ERICStorage,
        state: ERICStateManager,
        timeout: int = 60,
        max_retries: int = 3,
    ):
        """
        Initialize PDF downloader.

        Args:
            storage: Storage manager
            state: State manager
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts
        """
        self.storage = storage
        self.state = state
        self.timeout = timeout
        self.max_retries = max_retries

        # Create httpx client
        try:
            self.client = httpx.AsyncClient(
                timeout=httpx.Timeout(timeout),
                follow_redirects=True,
                headers={
                    'User-Agent': 'ERIC-Research-Scraper/1.0 (Educational Research)',
                },
                http2=True,
            )
        except ImportError:
            # h2 package not installed, fall back to HTTP/1.1
            logger.warning("HTTP/2 support not available, falling back to HTTP/1.1")
            self.client = httpx.AsyncClient(
                timeout=httpx.Timeout(timeout),
                follow_redirects=True,
                headers={
                    'User-Agent': 'ERIC-Research-Scraper/1.0 (Educational Research)',
                },
            )

        # Statistics
        self.downloaded_count = 0
        self.not_found_count = 0
        self.error_count = 0

    async def worker(self, worker_id: int):
        """
        Worker task to download PDFs from queue.

        Args:
            worker_id: Unique worker identifier
        """
        logger.info(f"Worker {worker_id} started")

        while True:
            # Dequeue next PDF
            item = self.state.dequeue_pdf()

            if not item:
                # Queue is empty - check if there are more items coming
                await asyncio.sleep(0.5)

                # Double-check queue is truly empty
                if self.state.get_pdf_queue_size() == 0:
                    logger.info(f"Worker {worker_id} finished (queue empty)")
                    break

                continue

            eric_id, pdf_url = item

            try:
                await self.download_pdf(eric_id, pdf_url)
            except Exception as e:
                logger.error(f"Worker {worker_id} unexpected error downloading {eric_id}: {e}")
                self.state.mark_error(eric_id, 'pdf_download', str(e))
                self.error_count += 1

        logger.info(
            f"Worker {worker_id} stats: "
            f"downloaded={self.downloaded_count}, "
            f"not_found={self.not_found_count}, "
            f"errors={self.error_count}"
        )

    async def download_pdf(self, eric_id: str, pdf_url: str):
        """
        Download single PDF with retry logic and validation.

        Args:
            eric_id: ERIC ID
            pdf_url: PDF download URL
        """
        last_error = None

        for attempt in range(self.max_retries):
            try:
                response = await self.client.get(pdf_url)

                # Handle 404 - PDF does not exist
                if response.status_code == 404:
                    self.state.mark_pdf_not_found(eric_id, pdf_url)
                    self.not_found_count += 1
                    logger.debug(f"PDF not found (404): {eric_id}")
                    return

                # Raise for other HTTP errors
                response.raise_for_status()

                # Get content
                content = response.content

                # Validate content type
                content_type = response.headers.get('content-type', '').lower()
                if 'pdf' not in content_type and 'application/octet-stream' not in content_type:
                    raise Exception(f"Unexpected content type: {content_type}")

                # Validate PDF header
                if not content.startswith(b'%PDF-'):
                    raise Exception("Invalid PDF header")

                # Validate size
                if len(content) < 1024:
                    raise Exception(f"PDF too small: {len(content)} bytes")

                # Compute content hash
                content_hash = compute_content_hash(content)

                # Save PDF to storage
                file_path = self.storage.write_pdf(content, eric_id)

                # Mark as downloaded in state
                self.state.mark_pdf_downloaded(
                    eric_id=eric_id,
                    pdf_url=pdf_url,
                    content_hash=content_hash,
                    file_path=str(file_path),
                    file_size=len(content),
                )

                self.downloaded_count += 1
                logger.info(
                    f"Downloaded PDF: {eric_id} ({len(content):,} bytes) "
                    f"[{self.downloaded_count} total]"
                )
                return

            except httpx.TimeoutException as e:
                last_error = f"timeout: {e}"
                if attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt) + (asyncio.get_event_loop().time() % 1)
                    logger.debug(
                        f"Timeout downloading {eric_id}, "
                        f"retry {attempt + 1}/{self.max_retries} after {wait_time:.1f}s"
                    )
                    await asyncio.sleep(wait_time)
                    continue

            except httpx.HTTPStatusError as e:
                last_error = f"http_{e.response.status_code}: {e}"

                # Don't retry 4xx errors (except 429 rate limit)
                if 400 <= e.response.status_code < 500:
                    if e.response.status_code == 429:
                        # Rate limited - wait longer
                        wait_time = 10 * (2 ** attempt)
                        logger.warning(
                            f"Rate limited (429) downloading {eric_id}, "
                            f"waiting {wait_time}s before retry"
                        )
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        # Other 4xx - don't retry
                        self.state.mark_pdf_error(eric_id, pdf_url, last_error)
                        self.error_count += 1
                        logger.warning(f"HTTP {e.response.status_code} error for {eric_id}: {last_error}")
                        return

                # Retry 5xx errors
                if attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt) + (asyncio.get_event_loop().time() % 1)
                    logger.debug(
                        f"HTTP {e.response.status_code} downloading {eric_id}, "
                        f"retry {attempt + 1}/{self.max_retries} after {wait_time:.1f}s"
                    )
                    await asyncio.sleep(wait_time)
                    continue

            except Exception as e:
                last_error = f"error: {e}"
                logger.debug(f"Error downloading {eric_id} (attempt {attempt + 1}): {e}")

                if attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt)
                    await asyncio.sleep(wait_time)
                    continue

        # All retries exhausted
        self.state.mark_pdf_error(eric_id, pdf_url, last_error)
        self.error_count += 1
        logger.error(
            f"Failed to download PDF {eric_id} after {self.max_retries} attempts: {last_error}"
        )

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
