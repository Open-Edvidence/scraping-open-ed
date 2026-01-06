# Data Files (Not Included in Git Repository)

This repository contains **code only**. The actual scraped data files are excluded from version control due to their size (~400+ MB total).

## Excluded Data Directories

The following directories are in `.gitignore` and must be downloaded separately:

### 1. **Practice Guides** (110 MB)
- **Directory:** `practice_guides/`
- **Contents:** 33 PDF files
- **Source:** https://ies.ed.gov/ncee/wwc/practiceguides
- **Download script:** `download_practice_guides.py`

### 2. **Intervention Reports** (138 MB)
- **Directory:** `intervention_reports/`
- **Contents:** 277 PDF files (full reports only)
- **Source:** https://ies.ed.gov/ncee/WWC/Search/Products?productType=2
- **Download script:** `download_intervention_reports.py`
- **Note:** 325 additional reports exist as web-only "snapshots" without PDFs

### 3. **National Academies Reports** (72 MB)
- **Directory:** `national academies reports/`
- **Contents:** 17 PDF files
- **Source:** Manual collection or separate scraper
- **Download script:** Not included in this repo

### 4. **Individual Studies HTML** (~200-300 MB when complete)
- **Directory:** `individual_studies_html/`
- **Contents:**
  - `html/` - Compressed HTML files (.zst format) for ~15,000 individual studies
  - `index/pages.jsonl.zst` - Metadata index
  - `state/crawl.sqlite` - Crawler state database
  - `logs/` - Crawl logs
- **Source:** https://ies.ed.gov/ncee/WWC/Study/*
- **Download script:** Use the `crawler` package
- **Command:**
  ```bash
  python -m crawler.main \
    --seeds all_studies_seeds.txt \
    --out individual_studies_html \
    --site-filter ies.ed.gov \
    --include-pattern "Study" \
    --max-pages 15000 \
    --concurrency 8 \
    --rps 2.0
  ```

### 5. **WWC Individual Study Table** (12 MB)
- **Directory:** `wwc individual study table/`
- **Contents:**
  - `Studies.csv` - 18,390 study reviews with metadata (12 MB)
  - `ReviewsDictionary.csv` - Data dictionary
  - `Findings.csv` - Research findings schema (currently empty)
- **Source:** WWC bulk data export or web scraping
- **Documentation:** See `WWC_DATA_GUIDE.md`

## How to Reproduce the Data

### Quick Start
```bash
# Install dependencies
pip install -e .

# Download practice guides
python3 download_practice_guides.py

# Download intervention reports
python3 download_intervention_reports.py

# Crawl individual study pages (takes ~8-10 hours)
python -m crawler.main \
  --seeds all_studies_seeds.txt \
  --out individual_studies_html \
  --site-filter ies.ed.gov \
  --include-pattern "Study" \
  --max-pages 15000 \
  --concurrency 8 \
  --rps 2.0
```

### Generate Seed Files
The `all_studies_seeds.txt` file can be regenerated from the Studies.csv:
```python
import csv

study_urls = set()
with open('wwc individual study table/Studies.csv', 'r') as f:
    reader = csv.DictReader(f)
    for row in reader:
        url = row.get('Study_Page_URL', '').strip()
        if url and url.startswith('/Study/'):
            full_url = 'https://ies.ed.gov/ncee/WWC' + url
            study_urls.add(full_url)

with open('all_studies_seeds.txt', 'w') as f:
    for url in sorted(study_urls):
        f.write(url + '\n')
```

## Excluded Log and Temporary Files

Also excluded from git:
- `*.log` - All log files
- `*_log.txt` - Download logs
- `all_failed_urls.txt` - Failed download tracking
- `still_failed_urls.txt` - Persistent failures
- `*.sqlite`, `*.db` - SQLite databases
- `*.zip` - Compressed archives

## Storage Requirements

If you download all data:
- **Total size:** ~500-600 MB
- **Individual studies (compressed):** ~200-300 MB
- **PDFs:** ~320 MB
- **CSV data:** ~12 MB

## Alternative: Use Existing Data Sources

Instead of scraping, you can:
1. **WWC Website:** Browse individual reports at https://ies.ed.gov/ncee/wwc/
2. **WWC Search:** Use their search interface at https://ies.ed.gov/ncee/WWC/Search
3. **ERIC Database:** Many studies are indexed at https://eric.ed.gov/
4. **Request bulk data:** Contact WWC directly for data exports

## Respecting Rate Limits

When running the scrapers:
- Default rate: 1-2 requests/second
- Honors robots.txt
- Implements delays between requests
- Be respectful of IES servers

## Data Updates

WWC continuously adds new studies and reports. To get the latest data:
1. Re-run the download scripts
2. Use `--resume` flag with crawler to only fetch new studies
3. Check WWC website for update dates

## Questions?

See the main `README.md` for more information about the crawler architecture and usage.
