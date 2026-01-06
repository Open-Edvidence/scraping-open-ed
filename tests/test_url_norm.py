"""Tests for URL normalization."""

import pytest

from crawler.utils import normalize_url, is_binary_url, get_domain


class TestURLNormalization:
    """Test URL normalization logic."""

    def test_lowercase_scheme_and_host(self):
        assert normalize_url("HTTP://EXAMPLE.COM/Path") == "http://example.com/Path"

    def test_remove_fragment(self):
        assert normalize_url("http://example.com/page#section") == "http://example.com/page"

    def test_keep_query_params(self):
        url = normalize_url("http://example.com/page?foo=bar&baz=qux")
        assert "foo=bar" in url
        assert "baz=qux" in url

    def test_sort_query_params(self):
        url1 = normalize_url("http://example.com/page?b=2&a=1")
        url2 = normalize_url("http://example.com/page?a=1&b=2")
        assert url1 == url2

    def test_remove_default_ports(self):
        assert normalize_url("http://example.com:80/page") == "http://example.com/page"
        assert normalize_url("https://example.com:443/page") == "https://example.com/page"

    def test_trailing_slash_removal(self):
        assert normalize_url("http://example.com/page/") == "http://example.com/page"
        # But keep root slash
        assert normalize_url("http://example.com/") == "http://example.com/"

    def test_idempotent(self):
        url = "http://example.com/page?a=1"
        assert normalize_url(normalize_url(url)) == normalize_url(url)


class TestBinaryURL:
    """Test binary URL detection."""

    def test_pdf_detected(self):
        assert is_binary_url("http://example.com/doc.pdf") is True

    def test_html_not_binary(self):
        assert is_binary_url("http://example.com/page.html") is False

    def test_no_extension(self):
        assert is_binary_url("http://example.com/page") is False

    def test_mixed_case(self):
        assert is_binary_url("http://example.com/Doc.PDF") is True


class TestDomain:
    """Test domain extraction."""

    def test_simple_domain(self):
        assert get_domain("http://example.com/page") == "example.com"

    def test_with_subdomain(self):
        assert get_domain("https://www.example.com/page") == "www.example.com"

    def test_with_port(self):
        assert get_domain("http://example.com:8080/page") == "example.com:8080"
