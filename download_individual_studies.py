#!/usr/bin/env python3
"""
Download all individual study PDFs from IES WWC website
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

def get_study_links(base_url):
    """Get all individual study detail page links"""
    print("Fetching individual studies search page...")
    print("(This may take a while - the page has 1,837 results...)")

    try:
        response = session.get(base_url, timeout=90)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')

        # Find all links to study detail pages
        study_links = []
        for link in soup.find_all('a', href=True):
            href = link['href']
            # Individual study detail pages have /Study/ in the URL
            if '/Study/' in href:
                full_url = urljoin(base_url, href)
                if full_url not in study_links:
                    study_links.append(full_url)

        return study_links
    except Exception as e:
        print(f"Error fetching study links: {e}")
        return []

def get_pdf_link_from_study_page(study_url, retry_count=3):
    """Extract PDF download link from an individual study detail page"""
    print(f"  Fetching: {study_url}")

    for attempt in range(retry_count):
        try:
            response = session.get(study_url, timeout=90)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, 'html.parser')

            # Strategy 1: Look for "Download" or "View" links with PDF
            for link in soup.find_all('a', href=True):
                text = link.get_text().strip().lower()
                href = link['href']

                # Check for download/view study links
                if any(keyword in text for keyword in ['download', 'view study', 'full study']):
                    if '.pdf' in href.lower():
                        full_url = urljoin(study_url, href)
                        print(f"    Found via download link: {full_url}")
                        return full_url

            # Strategy 2: Look for PDF links in the Studies directory
            for link in soup.find_all('a', href=True):
                href = link['href']

                if 'Studies' in href and '.pdf' in href.lower():
                    full_url = urljoin(study_url, href)
                    print(f"    Found via Studies directory: {full_url}")
                    return full_url

            # Strategy 3: Look for any PDF link on the page
            for link in soup.find_all('a', href=True):
                href = link['href']
                if '.pdf' in href.lower():
                    full_url = urljoin(study_url, href)
                    print(f"    Found via generic PDF search: {full_url}")
                    return full_url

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
            print(f"    ✗ Error fetching {study_url}: {e}")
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

def download_pdf(pdf_url, output_dir='individual_studies'):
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
    base_url = "https://ies.ed.gov/ncee/WWC/Search/Products?productType=3&includeIneligible=1"

    print("=" * 60)
    print("WWC Individual Studies Downloader")
    print("=" * 60)

    # Get all individual study detail page links
    study_links = get_study_links(base_url)
    print(f"\nFound {len(study_links)} individual study pages\n")

    # Visit each study page and download the PDF
    downloaded = []
    failed = []

    for i, study_url in enumerate(study_links, 1):
        print(f"[{i}/{len(study_links)}] Processing study page...")

        # Get PDF link from the study page
        pdf_url = get_pdf_link_from_study_page(study_url)

        if pdf_url:
            result = download_pdf(pdf_url)
            if result:
                downloaded.append(result)
            else:
                failed.append(study_url)
        else:
            failed.append(study_url)

        # Be nice to the server
        time.sleep(1.5)
        print()

        # Save progress every 100 studies
        if i % 100 == 0:
            print(f"--- Progress checkpoint: {i}/{len(study_links)} processed ---")
            print(f"    Downloaded so far: {len(downloaded)}")
            print(f"    Failed so far: {len(failed)}")
            print()

    # Summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Successfully downloaded: {len(downloaded)} PDFs")
    print(f"Failed: {len(failed)}")

    if downloaded:
        print(f"\nPDFs saved to: ./individual_studies/")

    if failed:
        print(f"\nFailed URLs ({len(failed)}):")
        # Write to file
        with open('failed_study_urls.txt', 'w') as f:
            for url in failed:
                f.write(f"{url}\n")
        print(f"Failed URLs saved to: failed_study_urls.txt")
        # Show first 20 for reference
        for url in failed[:20]:
            print(f"  - {url}")
        if len(failed) > 20:
            print(f"  ... and {len(failed) - 20} more")

if __name__ == "__main__":
    main()
