"""Async API client for ERIC with pagination support."""

import asyncio
import logging
from typing import AsyncIterator, Optional

import httpx

from .models import ERICRecord, ERICAPIResponse, ERICAPIResponseWrapper

logger = logging.getLogger(__name__)


class ERICAPIClient:
    """Async client for ERIC API with pagination and retry logic."""

    def __init__(
        self,
        base_url: str = "https://api.ies.ed.gov/eric/",
        timeout: int = 30,
        max_retries: int = 3,
    ):
        """
        Initialize ERIC API client.

        Args:
            base_url: ERIC API endpoint
            timeout: Request timeout in seconds
            max_retries: Maximum retry attempts
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.max_retries = max_retries

        # Create httpx client
        try:
            self.client = httpx.AsyncClient(
                timeout=httpx.Timeout(timeout),
                follow_redirects=True,
                headers={
                    'User-Agent': 'ERIC-Research-Scraper/1.0 (Educational Research)',
                    'Accept': 'application/json',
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
                    'Accept': 'application/json',
                },
            )

    async def fetch_page(
        self,
        start: int = 0,
        rows: int = 100,
        query: str = "*",
    ) -> ERICAPIResponse:
        """
        Fetch a single page of results from ERIC API.

        Args:
            start: Pagination offset (0-indexed)
            rows: Number of results per page (max 100)
            query: Search query (use "*" for all records)

        Returns:
            ERICAPIResponse with records

        Raises:
            Exception on API error
        """
        last_error = None

        for attempt in range(self.max_retries):
            try:
                # Build query parameters
                params = {
                    'search': query,
                    'start': start,
                    'rows': min(rows, 100),  # API max is 100
                    'format': 'json',
                }

                # Make request
                response = await self.client.get(self.base_url, params=params)

                # Check for HTTP errors
                response.raise_for_status()

                # Parse JSON
                data = response.json()

                # Handle API error responses
                if 'error' in data:
                    error_msg = data['error'].get('msg', 'Unknown API error')
                    raise Exception(f"ERIC API error: {error_msg}")

                # Parse and validate response
                wrapper = ERICAPIResponseWrapper.model_validate(data)
                return wrapper.response

            except httpx.TimeoutException as e:
                last_error = f"timeout: {e}"
                if attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt) + (asyncio.get_event_loop().time() % 1)
                    logger.debug(
                        f"Timeout fetching start={start}, retry {attempt + 1}/{self.max_retries} "
                        f"after {wait_time:.1f}s"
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
                        logger.warning(f"Rate limited (429), waiting {wait_time}s before retry")
                        await asyncio.sleep(wait_time)
                        continue
                    else:
                        # Other 4xx errors - don't retry
                        raise Exception(last_error)

                # Retry 5xx errors
                if attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt) + (asyncio.get_event_loop().time() % 1)
                    logger.debug(
                        f"HTTP error {e.response.status_code} fetching start={start}, "
                        f"retry {attempt + 1}/{self.max_retries} after {wait_time:.1f}s"
                    )
                    await asyncio.sleep(wait_time)
                    continue

            except Exception as e:
                last_error = f"unknown_error: {e}"
                logger.error(f"Unexpected error fetching start={start}: {e}")
                break

        # All retries exhausted
        raise Exception(f"Failed to fetch page start={start} after {self.max_retries} attempts: {last_error}")

    async def get_total_count(self, query: str = "*") -> int:
        """
        Get total number of records matching query.

        Args:
            query: Search query (use "*" for all records)

        Returns:
            Total number of records
        """
        response = await self.fetch_page(start=0, rows=1, query=query)
        return response.numFound

    async def iter_all_records(
        self,
        rows_per_page: int = 100,
        max_records: Optional[int] = None,
        query: str = "*",
        start_offset: int = 0,
    ) -> AsyncIterator[ERICRecord]:
        """
        Iterate through all ERIC records with automatic pagination.

        Args:
            rows_per_page: Records per API request (max 100)
            max_records: Maximum records to fetch (None for all)
            query: Search query (use "*" for all records)
            start_offset: Starting offset for resumability

        Yields:
            ERICRecord objects
        """
        start = start_offset
        fetched = 0
        total_records = None

        while True:
            # Fetch page
            try:
                api_response = await self.fetch_page(
                    start=start,
                    rows=rows_per_page,
                    query=query,
                )
            except Exception as e:
                logger.error(f"Failed to fetch page at start={start}: {e}")
                raise

            # Update total count on first fetch
            if total_records is None:
                total_records = api_response.numFound
                logger.info(f"Total records in ERIC database: {total_records:,}")

            # Yield records
            for record in api_response.docs:
                yield record
                fetched += 1

                # Check if we've hit max_records limit
                if max_records and fetched >= max_records:
                    logger.info(f"Reached max_records limit: {max_records:,}")
                    return

            # Check if we've reached the end
            if start + rows_per_page >= api_response.numFound:
                logger.info(f"Fetched all {fetched:,} records from ERIC API")
                break

            # Check if no more records in this page
            if len(api_response.docs) == 0:
                logger.warning(f"Empty response at start={start}, stopping pagination")
                break

            # Move to next page
            start += rows_per_page

            # Log progress every 1000 records
            if fetched % 1000 == 0:
                logger.debug(f"Progress: {fetched:,} / {total_records:,} records fetched")

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
