# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a web scraping utility designed to download practice guide PDFs from the IES What Works Clearinghouse (WWC) website. The script navigates through the practice guides listing page, extracts individual guide detail pages, locates PDF download links, and downloads all available practice guides to a local directory.

## Running the Script

Run the main scraper:
```bash
python3 download_practice_guides.py
```

The script will:
1. Fetch the main practice guides listing from https://ies.ed.gov/ncee/wwc/practiceguides
2. Extract all practice guide detail page URLs (containing `/PracticeGuide/`)
3. Visit each detail page to find PDF download links
4. Download PDFs to the `practice_guides/` directory
5. Skip already-downloaded files
6. Rate-limit requests (1 second delay between pages)

## Dependencies

The script requires the following Python packages:
- `requests` - HTTP client for fetching web pages and PDFs
- `beautifulsoup4` - HTML parsing to extract links and content

Install dependencies:
```bash
pip3 install requests beautifulsoup4
```

## Architecture

### Single-File Design
The entire scraper is contained in `download_practice_guides.py` as a standalone script with these key functions:

- `get_practice_guide_links(base_url)` - Scrapes the main listing page to find all practice guide detail pages
- `get_pdf_link_from_guide_page(guide_url)` - Extracts the PDF download URL from an individual practice guide page
- `sanitize_filename(url)` - Cleans up PDF filenames from URLs
- `download_pdf(pdf_url, output_dir)` - Downloads a PDF file with progress tracking and duplicate checking
- `main()` - Orchestrates the full scraping workflow

### Scraping Strategy
The script uses a two-phase approach:
1. **Discovery Phase**: Identify all practice guide detail pages by looking for URLs containing `/PracticeGuide/`
2. **Download Phase**: Visit each detail page, locate PDF links (by `.pdf` extension or link text containing "download"/"pdf"), and download

### Output
PDFs are saved to `practice_guides/` directory. The script prints progress for each guide and provides a summary of successful downloads and failures.
