"""HTML parsing and RIS detection."""

import re
from typing import Optional

from selectolax.parser import HTMLParser

from .models import RISDetectorResult
from .utils import clean_text


def extract_title(html: str) -> Optional[str]:
    """Extract title from HTML."""
    try:
        tree = HTMLParser(html)
        title_node = tree.css_first('title')
        if title_node:
            return clean_text(title_node.text())
    except Exception:
        pass
    return None


def extract_headings(html: str) -> list[str]:
    """Extract H1 and H2 text from HTML."""
    try:
        tree = HTMLParser(html)
        headings = []
        for tag in ['h1', 'h2']:
            for node in tree.css(tag):
                text = clean_text(node.text())
                if text:
                    headings.append(text)
        return headings
    except Exception:
        return []


def extract_visible_text(html: str) -> str:
    """Extract visible text from HTML (excluding scripts/styles)."""
    try:
        tree = HTMLParser(html)

        # Remove script and style tags
        for node in tree.css('script, style'):
            node.decompose()

        # Get text from body or entire document
        body = tree.css_first('body')
        if body:
            text = body.text(separator=' ')
        else:
            text = tree.body.text(separator=' ')

        return clean_text(text)
    except Exception:
        return ""


def detect_standards_version(html: str) -> str:
    """Detect WWC standards version from page content."""
    patterns = [
        (r'version\s+5\.0', '5.0'),
        (r'v5\.0', '5.0'),
        (r'standards\s+5\.0', '5.0'),
        (r'version\s+4\.1', '4.1'),
        (r'v4\.1', '4.1'),
        (r'standards\s+4\.1', '4.1'),
        (r'version\s+4\.0', '4.0'),
        (r'v4\.0', '4.0'),
    ]

    html_lower = html.lower()
    for pattern, version in patterns:
        if re.search(pattern, html_lower):
            return version

    return "unknown"


def detect_ris_page(html: str, title: Optional[str] = None) -> RISDetectorResult:
    """
    Detect if page is a Review of Individual Studies (RIS) using heuristics.

    Rules (additive scoring, threshold ≥ 0.6):
    1) Title contains "Review of Individual Studies" (+0.5)
    2) H1/H2 contains "Review of Individual Studies" (+0.4)
    3) Label phrases present (+0.25)
    4) WWC + study indicators (+0.2)
    5) Table headers present (+0.25)
    6) Negative rules: explicitly labeled as other doc types (-0.6)
    """
    score = 0.0
    matched_rules = []

    html_lower = html.lower()

    # Extract title if not provided
    if title is None:
        title = extract_title(html) or ""
    title_lower = title.lower()

    # Rule 1: Title contains RIS keywords
    ris_title_keywords = ["review of individual studies", "wwc review of individual studies"]
    if any(kw in title_lower for kw in ris_title_keywords):
        score += 0.5
        matched_rules.append("title_contains_ris")

    # Rule 2: H1/H2 contains RIS keywords
    headings = extract_headings(html)
    headings_text = " ".join(headings).lower()
    if any(kw in headings_text for kw in ris_title_keywords):
        score += 0.4
        matched_rules.append("h1_h2_contains_ris")

    # Rule 3: WWC standards label phrases
    label_phrases = [
        "meets wwc standards without reservations",
        "meets wwc standards with reservations",
        "does not meet wwc standards",
        "single case design",
        "regression discontinuity design",
    ]
    if any(phrase in html_lower for phrase in label_phrases):
        score += 0.25
        matched_rules.append("wwc_standards_labels")

    # Rule 4: WWC + study detail indicators
    has_wwc = "wwc" in html_lower
    study_indicators = ["intervention name:", "study details", "outcome domain"]
    has_indicators = any(ind in html_lower for ind in study_indicators)
    if has_wwc and has_indicators:
        score += 0.2
        matched_rules.append("wwc_plus_study_indicators")

    # Rule 5: Table header tokens (outcome research indicators)
    table_headers = [
        "outcome domain",
        "measure",
        "subgroup",
        "sample size",
        "effect size",
        "improvement index",
        "statistical significance",
    ]
    if any(header in html_lower for header in table_headers):
        score += 0.25
        matched_rules.append("outcome_table_headers")

    # Rule 6: Negative rules (subtract points)
    negative_phrases = [
        "intervention report",
        "practice guide",
        "procedures & standards handbook",
        "procedures and standards handbook",
    ]
    # Check if explicitly labeled as these types in title or prominent headings
    check_text = (title_lower + " " + headings_text).lower()
    if any(phrase in check_text for phrase in negative_phrases):
        score -= 0.6
        matched_rules.append("negative_explicit_label")

    # Clamp score to [0, 1]
    score = max(0.0, min(1.0, score))

    # Detect standards version
    standards_version = detect_standards_version(html)

    return RISDetectorResult(
        matched_rules=matched_rules,
        score=score,
        standards_version_hint=standards_version,
    )


def extract_links(html: str, base_url: str) -> list[str]:
    """Extract all anchor hrefs from HTML."""
    from urllib.parse import urljoin

    links = []
    try:
        tree = HTMLParser(html)
        for node in tree.css('a[href]'):
            href = node.attributes.get('href', '')
            if href:
                # Make absolute
                absolute_url = urljoin(base_url, href)
                links.append(absolute_url)
    except Exception:
        pass

    return links
