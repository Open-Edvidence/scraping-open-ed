#!/usr/bin/env python3
"""
Retry downloading ALL failed intervention reports with improved PDF detection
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

def load_failed_urls(filename='clean_failed_urls.txt'):
    """Load failed URLs from file"""
    with open(filename, 'r') as f:
        return [line.strip() for line in f if line.strip()]

def get_pdf_link_from_report_page(report_url, retry_count=3):
    """Extract PDF download link from an intervention report detail page with retry logic"""
    print(f"  Fetching: {report_url}")

    for attempt in range(retry_count):
        try:
            response = session.get(report_url, timeout=90)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, 'html.parser')

            # Strategy 1: Look for "Download the Full Report" link (improved detection)
            for link in soup.find_all('a', href=True):
                text = link.get_text().strip().lower()
                href = link['href']

                # Check for "download the full report" (with file size)
                if 'download the full report' in text:
                    full_url = urljoin(report_url, href)
                    print(f"    Found via 'Download the Full Report': {full_url}")
                    return full_url

            # Strategy 2: Look for PDF links with "Report" in the filename
            for link in soup.find_all('a', href=True):
                href = link['href']

                if 'InterventionReports' in href and 'Report' in href:
                    # Skip briefs, snapshots, executive summaries
                    if not any(word in href for word in ['Brief', 'Snapshot', 'Executive', 'Executive_Summary']):
                        if '.pdf' in href.lower() or '.PDF' in href:
                            full_url = urljoin(report_url, href)
                            print(f"    Found via filename pattern: {full_url}")
                            return full_url

            # Strategy 3: Look for any PDF in InterventionReports directory (last resort)
            pdf_links = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                if 'InterventionReports' in href and ('.pdf' in href.lower() or '.PDF' in href):
                    pdf_links.append(urljoin(report_url, href))

            if pdf_links:
                # Prefer links with "Report" or longer filenames (usually the full report)
                report_pdfs = [p for p in pdf_links if 'Report' in p]
                if report_pdfs:
                    # Sort by length (longer filenames often indicate full reports)
                    report_pdfs.sort(key=len, reverse=True)
                    print(f"    Found via last resort (Report in name): {report_pdfs[0]}")
                    return report_pdfs[0]
                else:
                    # Just take the longest PDF link
                    pdf_links.sort(key=len, reverse=True)
                    print(f"    Found via last resort (longest PDF): {pdf_links[0]}")
                    return pdf_links[0]

            print(f"    ✗ No PDF found on page")
            return None

        except requests.exceptions.Timeout:
            print(f"    Timeout on attempt {attempt + 1}/{retry_count}")
            if attempt < retry_count - 1:
                time.sleep(2)
                continue
            else:
                print(f"    ✗ Error: Timeout after {retry_count} attempts")
                return None
        except Exception as e:
            print(f"    ✗ Error fetching {report_url}: {e}")
            return None

def sanitize_filename(url):
    """Extract a clean filename from the URL"""
    # Get the last part of the URL
    filename = url.split('/')[-1]
    # Remove query parameters
    filename = filename.split('?')[0]
    # Ensure it has .pdf extension
    if not filename.lower().endswith('.pdf'):
        filename += '.pdf'
    return filename

def download_pdf(pdf_url, output_dir='intervention_reports'):
    """Download a PDF file with retry logic"""
    os.makedirs(output_dir, exist_ok=True)

    filename = sanitize_filename(pdf_url)
    filepath = os.path.join(output_dir, filename)

    # Skip if already downloaded
    if os.path.exists(filepath):
        print(f"    Skipping (already exists): {filename}")
        return filepath

    print(f"    Downloading: {filename}")
    try:
        response = session.get(pdf_url, stream=True, timeout=120)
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
    # Load failed URLs from file
    failed_urls = load_failed_urls()

    print("=" * 60)
    print("WWC Intervention Reports - Retry ALL Failed Downloads")
    print("=" * 60)
    print(f"\nRetrying {len(failed_urls)} failed URLs\n")

    # Visit each report page and download the PDF
    downloaded = []
    still_failed = []

    for i, report_url in enumerate(failed_urls, 1):
        print(f"[{i}/{len(failed_urls)}] Processing report page...")

        # Get PDF link from the report page (with retry logic)
        pdf_url = get_pdf_link_from_report_page(report_url)

        if pdf_url:
            result = download_pdf(pdf_url)
            if result:
                downloaded.append(result)
            else:
                still_failed.append(report_url)
        else:
            still_failed.append(report_url)

        # Be nice to the server
        time.sleep(1.5)
        print()

    # Summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Successfully downloaded: {len(downloaded)} PDFs")
    print(f"Still failed: {len(still_failed)}")

    if downloaded:
        print(f"\nPDFs saved to: ./intervention_reports/")

    if still_failed:
        print(f"\nStill failed URLs ({len(still_failed)}):")
        # Write to file for future reference
        with open('still_failed_urls.txt', 'w') as f:
            for url in still_failed:
                f.write(f"{url}\n")
                print(f"  - {url}")
        print(f"\nStill failed URLs saved to: still_failed_urls.txt")

if __name__ == "__main__":
    main()
