#!/usr/bin/env python3
"""
Download all practice guide PDFs from IES WWC website
"""

import requests
from bs4 import BeautifulSoup
import os
import re
from urllib.parse import urljoin
import time

def get_practice_guide_links(base_url):
    """Get all practice guide detail page links"""
    print("Fetching main practice guides page...")
    response = requests.get(base_url)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, 'html.parser')

    # Find all links to practice guide detail pages
    guide_links = []
    for link in soup.find_all('a', href=True):
        href = link['href']
        # Practice guide detail pages have /PracticeGuide/ in the URL
        if '/PracticeGuide/' in href and href not in guide_links:
            full_url = urljoin(base_url, href)
            guide_links.append(full_url)

    return guide_links

def get_pdf_link_from_guide_page(guide_url):
    """Extract PDF download link from a practice guide detail page"""
    print(f"  Fetching: {guide_url}")
    try:
        response = requests.get(guide_url)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        # Look for PDF links
        for link in soup.find_all('a', href=True):
            href = link['href']
            text = link.get_text().lower()

            # Check if it's a PDF link (either by extension or by link text)
            if href.endswith('.pdf') or 'download' in text or 'pdf' in text:
                if 'PracticeGuide' in href or 'Docs' in href:
                    return urljoin(guide_url, href)

        return None
    except Exception as e:
        print(f"    Error fetching {guide_url}: {e}")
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

def download_pdf(pdf_url, output_dir='practice_guides'):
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
        response = requests.get(pdf_url, stream=True)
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
    base_url = "https://ies.ed.gov/ncee/wwc/practiceguides"

    print("=" * 60)
    print("WWC Practice Guides Downloader")
    print("=" * 60)

    # Get all practice guide detail page links
    guide_links = get_practice_guide_links(base_url)
    print(f"\nFound {len(guide_links)} practice guide pages\n")

    # Visit each guide page and download the PDF
    downloaded = []
    failed = []

    for i, guide_url in enumerate(guide_links, 1):
        print(f"[{i}/{len(guide_links)}] Processing guide page...")

        # Get PDF link from the guide page
        pdf_url = get_pdf_link_from_guide_page(guide_url)

        if pdf_url:
            result = download_pdf(pdf_url)
            if result:
                downloaded.append(result)
            else:
                failed.append(guide_url)
        else:
            print(f"    ✗ No PDF found on page")
            failed.append(guide_url)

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
        print(f"\nPDFs saved to: ./practice_guides/")

    if failed:
        print(f"\nFailed URLs:")
        for url in failed:
            print(f"  - {url}")

if __name__ == "__main__":
    main()
