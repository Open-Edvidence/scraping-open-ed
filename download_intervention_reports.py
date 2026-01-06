#!/usr/bin/env python3
"""
Download all intervention report PDFs from IES WWC website
"""

import requests
from bs4 import BeautifulSoup
import os
import re
from urllib.parse import urljoin
import time

# HTTP headers to mimic a browser
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# Create a session for better connection management
session = requests.Session()
session.headers.update(HEADERS)

def get_intervention_report_links(base_url):
    """Get all intervention report detail page links"""
    print("Fetching intervention reports search page...")
    print("(This may take a while - the page has 619 results...)")
    response = session.get(base_url, timeout=60)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, 'html.parser')

    # Find all links to intervention report detail pages
    report_links = []
    for link in soup.find_all('a', href=True):
        href = link['href']
        # Intervention report detail pages have /InterventionReport/ in the URL
        if '/InterventionReport/' in href:
            full_url = urljoin(base_url, href)
            if full_url not in report_links:
                report_links.append(full_url)

    return report_links

def get_pdf_link_from_report_page(report_url):
    """Extract PDF download link from an intervention report detail page"""
    print(f"  Fetching: {report_url}")
    try:
        response = session.get(report_url, timeout=30)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        # Look for "Download the Full Report" link
        for link in soup.find_all('a', href=True):
            href = link['href']
            text = link.get_text().strip().lower()

            # Check if it's the full report download link (case-insensitive)
            if 'download the full report' in text and href.lower().endswith('.pdf'):
                return urljoin(report_url, href)

            # Fallback: look for PDF links in the Docs/InterventionReports directory
            if href.lower().endswith('.pdf') and 'InterventionReports' in href:
                # Skip briefs, executive summaries, etc - we want the full report
                if 'brief' not in href.lower() and 'executive' not in href.lower() and 'snapshot' not in href.lower():
                    return urljoin(report_url, href)

        return None
    except Exception as e:
        print(f"    Error fetching {report_url}: {e}")
        return None

def sanitize_filename(url):
    """Extract a clean filename from the URL"""
    # Get the last part of the URL
    filename = url.split('/')[-1]
    # Remove query parameters
    filename = filename.split('?')[0]
    # Ensure it has .pdf extension
    if not filename.endswith('.pdf'):
        filename += '.pdf'
    return filename

def download_pdf(pdf_url, output_dir='intervention_reports'):
    """Download a PDF file"""
    os.makedirs(output_dir, exist_ok=True)

    filename = sanitize_filename(pdf_url)
    filepath = os.path.join(output_dir, filename)

    # Skip if already downloaded
    if os.path.exists(filepath):
        print(f"    Skipping (already exists): {filename}")
        return filepath

    print(f"    Downloading: {filename}")
    try:
        response = session.get(pdf_url, stream=True, timeout=60)
        response.raise_for_status()

        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        print(f"    ✓ Saved: {filename}")
        return filepath
    except Exception as e:
        print(f"    ✗ Error downloading {pdf_url}: {e}")
        return None

def main():
    base_url = "https://ies.ed.gov/ncee/WWC/Search/Products?productType=2"

    print("=" * 60)
    print("WWC Intervention Reports Downloader")
    print("=" * 60)

    # Get all intervention report detail page links
    report_links = get_intervention_report_links(base_url)
    print(f"\nFound {len(report_links)} intervention report pages\n")

    # Visit each report page and download the PDF
    downloaded = []
    failed = []

    for i, report_url in enumerate(report_links, 1):
        print(f"[{i}/{len(report_links)}] Processing report page...")

        # Get PDF link from the report page
        pdf_url = get_pdf_link_from_report_page(report_url)

        if pdf_url:
            result = download_pdf(pdf_url)
            if result:
                downloaded.append(result)
            else:
                failed.append(report_url)
        else:
            print(f"    ✗ No PDF found on page")
            failed.append(report_url)

        # Be nice to the server
        time.sleep(1)
        print()

    # Summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Successfully downloaded: {len(downloaded)} PDFs")
    print(f"Failed: {len(failed)}")

    if downloaded:
        print(f"\nPDFs saved to: ./intervention_reports/")

    if failed:
        print(f"\nFailed URLs:")
        for url in failed:
            print(f"  - {url}")

if __name__ == "__main__":
    main()
