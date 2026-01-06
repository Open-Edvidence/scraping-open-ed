#!/usr/bin/env python3
"""
Retry downloading failed intervention reports with improved PDF detection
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

# Failed URLs from previous run
FAILED_URLS = [
    "https://ies.ed.gov/ncee/WWC/InterventionReport/695",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/702",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/575",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/545",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/535",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/536",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/551",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/552",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/553",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/540",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/532",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/509",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/514",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/515",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/529",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/455",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/520",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/522",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/482",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/583",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/501",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/500",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/503",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/505",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/486",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/487",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/488",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/489",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/490",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/491",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/492",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/493",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/461",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/463",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/466",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/467",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/468",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/459",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/479",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/470",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/471",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/472",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/473",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/476",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/477",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/443",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/444",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/437",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/438",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/439",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/440",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/441",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/453",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/450",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/55",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/48",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/58",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/65",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/66",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/67",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/86",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/80",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/102",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/107",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/108",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/113",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/114",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/115",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/7",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/5",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/6",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/27",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/25",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/28",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/29",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/31",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/35",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/36",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/37",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/561",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/42",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/43",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/50",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/52",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/53",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/39",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/41",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/18",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/21",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/23",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/24",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/134",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/137",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/138",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/140",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/117",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/119",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/123",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/101",
    "https://ies.ed.gov/ncee/WWC/InterventionReport/154",
]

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
    print("=" * 60)
    print("WWC Intervention Reports - Retry Failed Downloads")
    print("=" * 60)
    print(f"\nRetrying {len(FAILED_URLS)} failed URLs\n")

    # Visit each report page and download the PDF
    downloaded = []
    still_failed = []

    for i, report_url in enumerate(FAILED_URLS, 1):
        print(f"[{i}/{len(FAILED_URLS)}] Processing report page...")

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
        print(f"\nStill failed URLs:")
        for url in still_failed:
            print(f"  - {url}")

if __name__ == "__main__":
    main()
