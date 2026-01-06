"""Tests for RIS page detection heuristics."""

import pytest

from crawler.parse import detect_ris_page, extract_title, extract_headings


class TestRISDetector:
    """Test RIS page detection."""

    def test_positive_title_match(self):
        html = """
        <html>
            <head><title>WWC Review of Individual Studies - Study Name</title></head>
            <body>
                <p>Meets WWC standards without reservations</p>
                <p>Intervention Name: Test Program</p>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.score >= 0.6
        assert "title_contains_ris" in result.matched_rules

    def test_positive_h1_match(self):
        html = """
        <html>
            <head><title>Study</title></head>
            <body>
                <h1>Review of Individual Studies</h1>
                <p>Meets WWC standards without reservations</p>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.score >= 0.6
        assert "h1_h2_contains_ris" in result.matched_rules
        assert "wwc_standards_labels" in result.matched_rules

    def test_positive_full_ris_page(self):
        html = """
        <html>
            <head><title>WWC Review of Individual Studies</title></head>
            <body>
                <h1>Study Details</h1>
                <p>Meets WWC standards with reservations</p>
                <p>Intervention Name: Test Intervention</p>
                <table>
                    <tr><th>Outcome Domain</th><th>Effect Size</th></tr>
                    <tr><td>Math</td><td>0.25</td></tr>
                </table>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.score >= 0.6
        # Note: is_ris is determined by caller based on score threshold
        assert "title_contains_ris" in result.matched_rules
        assert "wwc_standards_labels" in result.matched_rules
        assert "wwc_plus_study_indicators" in result.matched_rules
        assert "outcome_table_headers" in result.matched_rules

    def test_negative_intervention_report(self):
        html = """
        <html>
            <head><title>Intervention Report: Program Name</title></head>
            <body>
                <h1>Intervention Report</h1>
                <p>WWC intervention report content</p>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.score < 0.6
        assert "negative_explicit_label" in result.matched_rules

    def test_negative_practice_guide(self):
        html = """
        <html>
            <head><title>Practice Guide - Teaching Math</title></head>
            <body>
                <h1>WWC Practice Guide</h1>
                <p>Evidence-based recommendations</p>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.score < 0.6

    def test_negative_generic_page(self):
        html = """
        <html>
            <head><title>About WWC</title></head>
            <body>
                <h1>What is the What Works Clearinghouse?</h1>
                <p>General information about WWC</p>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.score < 0.6

    def test_standards_version_detection(self):
        html = """
        <html>
            <body>
                <p>This review uses WWC Standards Version 5.0</p>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.standards_version_hint == "5.0"

    def test_standards_version_v4_1(self):
        html = """
        <html>
            <body>
                <p>Reviewed under v4.1 standards</p>
            </body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.standards_version_hint == "4.1"

    def test_standards_version_unknown(self):
        html = """
        <html>
            <body><p>No version mentioned</p></body>
        </html>
        """
        result = detect_ris_page(html)
        assert result.standards_version_hint == "unknown"


class TestHTMLExtraction:
    """Test HTML parsing utilities."""

    def test_extract_title(self):
        html = "<html><head><title>  Test Title  </title></head></html>"
        assert extract_title(html) == "Test Title"

    def test_extract_title_missing(self):
        html = "<html><head></head><body>No title</body></html>"
        assert extract_title(html) is None

    def test_extract_headings(self):
        html = """
        <html>
            <body>
                <h1>Heading 1</h1>
                <h2>Heading 2</h2>
                <h3>Heading 3</h3>
            </body>
        </html>
        """
        headings = extract_headings(html)
        assert "Heading 1" in headings
        assert "Heading 2" in headings
        assert "Heading 3" not in headings  # Only H1 and H2

    def test_extract_headings_cleans_whitespace(self):
        html = "<html><body><h1>  Spaced   Out  </h1></body></html>"
        headings = extract_headings(html)
        assert headings[0] == "Spaced Out"
