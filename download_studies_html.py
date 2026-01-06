#!/usr/bin/env python3
"""
Download all individual study pages as HTML from IES WWC website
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
    print("(This page contains all 1,837 study links...)")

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

def sanitize_filename(url):
    """Extract a clean filename from the study URL"""
    # Extract study ID from URL
    # Example: https://ies.ed.gov/ncee/WWC/Study/91065 -> study_91065.html
    study_id = url.rstrip('/').split('/')[-1]
    return f"study_{study_id}.html"

def download_study_html(study_url, output_dir='individual_studies_html'):
    """Download a study page as HTML"""
    os.makedirs(output_dir, exist_ok=True)

    filename = sanitize_filename(study_url)
    filepath = os.path.join(output_dir, filename)

    # Skip if already downloaded
    if os.path.exists(filepath):
        return ('skipped', filepath)

    try:
        response = session.get(study_url, timeout=90)
        response.raise_for_status()

        # Save the HTML content
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(response.text)

        return ('success', filepath)
    except Exception as e:
        return ('failed', str(e))

def main():
    base_url = "https://ies.ed.gov/ncee/WWC/Search/Products?productType=3&includeIneligible=1"

    print("=" * 60)
    print("WWC Individual Studies HTML Downloader")
    print("=" * 60)

    # Get all individual study detail page links
    study_links = get_study_links(base_url)
    print(f"\nFound {len(study_links)} individual study pages\n")

    if not study_links:
        print("No study links found. Exiting.")
        return

    # Download each study page as HTML
    downloaded = 0
    skipped = 0
    failed = []

    for i, study_url in enumerate(study_links, 1):
        print(f"[{i}/{len(study_links)}] {study_url.split('/')[-1]}...", end=' ')

        status, result = download_study_html(study_url)

        if status == 'success':
            downloaded += 1
            print(f"✓ Saved")
        elif status == 'skipped':
            skipped += 1
            print(f"⊘ Skipped (exists)")
        else:
            failed.append((study_url, result))
            print(f"✗ Failed: {result}")

        # Be nice to the server
        time.sleep(0.5)

        # Progress checkpoint every 100 studies
        if i % 100 == 0:
            print()
            print(f"--- Progress checkpoint: {i}/{len(study_links)} ---")
            print(f"    Downloaded: {downloaded}")
            print(f"    Skipped: {skipped}")
            print(f"    Failed: {len(failed)}")
            print()

    # Summary
    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Successfully downloaded: {downloaded} HTML files")
    print(f"Skipped (already exists): {skipped}")
    print(f"Failed: {len(failed)}")
    print(f"Total unique files: {downloaded + skipped}")

    if downloaded + skipped > 0:
        print(f"\nHTML files saved to: ./individual_studies_html/")

    if failed:
        print(f"\nFailed URLs ({len(failed)}):")
        # Write to file
        with open('failed_study_html_urls.txt', 'w') as f:
            for url, error in failed:
                f.write(f"{url}\t{error}\n")
        print(f"Failed URLs saved to: failed_study_html_urls.txt")
        # Show first 10 for reference
        for url, error in failed[:10]:
            print(f"  - {url}: {error}")
        if len(failed) > 10:
            print(f"  ... and {len(failed) - 10} more")

if __name__ == "__main__":
    main()
