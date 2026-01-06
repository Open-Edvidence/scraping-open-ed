"""Robots.txt parser and cache."""

import logging
from typing import Optional
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

logger = logging.getLogger(__name__)


class RobotsCache:
    """Cache for robots.txt parsers by domain."""

    def __init__(self):
        self._cache: dict[str, tuple[RobotFileParser, Optional[float]]] = {}
        self._user_agent = "WWC-RIS-Crawler/0.1"

    async def is_allowed(self, url: str) -> tuple[bool, Optional[float]]:
        """
        Check if URL is allowed by robots.txt.

        Returns:
            (allowed, crawl_delay) tuple
        """
        parsed = urlparse(url)
        domain = parsed.netloc.lower()

        if domain not in self._cache:
            await self._fetch_robots(domain, parsed.scheme)

        parser, crawl_delay = self._cache.get(domain, (None, None))

        if parser is None:
            # No robots.txt or fetch failed - allow by default
            return True, crawl_delay

        allowed = parser.can_fetch(self._user_agent, url)
        return allowed, crawl_delay

    async def _fetch_robots(self, domain: str, scheme: str):
        """Fetch and parse robots.txt for domain."""
        robots_url = f"{scheme}://{domain}/robots.txt"

        parser = RobotFileParser()
        parser.set_url(robots_url)

        try:
            # Note: RobotFileParser.read() is synchronous and blocking
            # In production, you'd want to use httpx to fetch async
            # For simplicity, we'll use the built-in read() method
            parser.read()

            # Extract crawl-delay if present
            crawl_delay = None
            if parser.default_entry:
                for line in parser.default_entry.rulelines:
                    if hasattr(line, 'delay'):
                        crawl_delay = float(line.delay)
                        break

            self._cache[domain] = (parser, crawl_delay)
            logger.info(f"Loaded robots.txt for {domain}, crawl-delay: {crawl_delay}")

        except Exception as e:
            logger.warning(f"Failed to fetch robots.txt for {domain}: {e}")
            # Allow crawling if robots.txt can't be fetched
            self._cache[domain] = (None, None)
