"""Tests for robots.txt handling."""

import pytest
from unittest.mock import Mock, patch
from urllib.robotparser import RobotFileParser

from crawler.robots import RobotsCache


class TestRobotsCache:
    """Test robots.txt caching and checking."""

    @pytest.mark.asyncio
    async def test_allow_by_default_on_fetch_failure(self):
        """If robots.txt can't be fetched, allow crawling."""
        cache = RobotsCache()

        with patch.object(RobotFileParser, 'read', side_effect=Exception("Network error")):
            allowed, delay = await cache.is_allowed("http://example.com/page")

        assert allowed is True
        assert delay is None

    @pytest.mark.asyncio
    async def test_caches_robots_per_domain(self):
        """Robots.txt should be cached per domain."""
        cache = RobotsCache()

        # First call fetches
        with patch.object(RobotFileParser, 'read'):
            await cache.is_allowed("http://example.com/page1")

        # Second call uses cache
        assert "example.com" in cache._cache

        # Different domain fetches again
        with patch.object(RobotFileParser, 'read'):
            await cache.is_allowed("http://other.com/page")

        assert "other.com" in cache._cache

    @pytest.mark.asyncio
    async def test_user_agent_used(self):
        """User agent should be used in can_fetch check."""
        cache = RobotsCache()

        # Mock parser that always allows
        mock_parser = Mock()
        mock_parser.can_fetch.return_value = True

        with patch.object(RobotFileParser, 'read'):
            with patch.object(RobotFileParser, '__init__', return_value=None):
                cache._cache["example.com"] = (mock_parser, None)

                allowed, _ = await cache.is_allowed("http://example.com/page")

                # Check can_fetch was called with our user agent
                mock_parser.can_fetch.assert_called_once()
                args = mock_parser.can_fetch.call_args[0]
                assert args[0] == "WWC-RIS-Crawler/0.1"
