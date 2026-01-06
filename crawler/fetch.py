"""HTTP fetching with retries and compression."""

import asyncio
import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


class Fetcher:
    """HTTP client with retry logic and rate limiting."""

    def __init__(
        self,
        timeout: int = 20,
        max_retries: int = 3,
        use_playwright: bool = False,
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.use_playwright = use_playwright

        # Create httpx client (HTTP/2 if available, otherwise HTTP/1.1)
        try:
            self.client = httpx.AsyncClient(
                timeout=httpx.Timeout(timeout),
                follow_redirects=True,
                headers={
                    'User-Agent': 'WWC-RIS-Crawler/0.1 (Educational Research; +https://ies.ed.gov)',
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
                    'User-Agent': 'WWC-RIS-Crawler/0.1 (Educational Research; +https://ies.ed.gov)',
                },
            )

        self.playwright_browser = None

    async def fetch(self, url: str) -> tuple[int, str, bytes, str]:
        """
        Fetch URL with retries.

        Returns:
            (status_code, final_url, content, content_type)

        Raises:
            Exception on fetch failure
        """
        last_error = None

        for attempt in range(self.max_retries):
            try:
                response = await self.client.get(url)

                # Return successful response
                return (
                    response.status_code,
                    str(response.url),
                    response.content,
                    response.headers.get('content-type', 'text/html'),
                )

            except httpx.TimeoutException as e:
                last_error = f"timeout: {e}"
                if attempt < self.max_retries - 1:
                    # Exponential backoff with jitter
                    wait_time = (2 ** attempt) + (asyncio.get_event_loop().time() % 1)
                    logger.debug(f"Timeout fetching {url}, retry {attempt + 1}/{self.max_retries} after {wait_time:.1f}s")
                    await asyncio.sleep(wait_time)
                    continue

            except (httpx.HTTPStatusError, httpx.RequestError) as e:
                last_error = f"http_error: {e}"
                # Don't retry 4xx errors (except 429)
                if isinstance(e, httpx.HTTPStatusError):
                    if 400 <= e.response.status_code < 500 and e.response.status_code != 429:
                        raise Exception(last_error)

                if attempt < self.max_retries - 1:
                    wait_time = (2 ** attempt) + (asyncio.get_event_loop().time() % 1)
                    logger.debug(f"Error fetching {url}, retry {attempt + 1}/{self.max_retries} after {wait_time:.1f}s")
                    await asyncio.sleep(wait_time)
                    continue

            except Exception as e:
                last_error = f"unknown_error: {e}"
                break

        # All retries exhausted - try playwright fallback if enabled
        if self.use_playwright:
            try:
                return await self._fetch_with_playwright(url)
            except Exception as e:
                last_error = f"playwright_failed: {e}"

        # Final failure
        raise Exception(last_error)

    async def _fetch_with_playwright(self, url: str) -> tuple[int, str, bytes, str]:
        """Fallback fetch using Playwright for JavaScript-heavy pages."""
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            raise Exception("playwright not installed")

        if not self.playwright_browser:
            playwright = await async_playwright().start()
            self.playwright_browser = await playwright.chromium.launch()

        page = await self.playwright_browser.new_page()
        try:
            response = await page.goto(url, timeout=self.timeout * 1000)
            content = await page.content()

            status = response.status if response else 200
            final_url = page.url
            content_bytes = content.encode('utf-8')

            return status, final_url, content_bytes, 'text/html'
        finally:
            await page.close()

    async def close(self):
        """Close HTTP client and browser."""
        await self.client.aclose()

        if self.playwright_browser:
            await self.playwright_browser.close()
