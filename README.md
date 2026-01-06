# Open Education Data Scrapers

Production-grade scrapers for education research databases.

## Available Scrapers

### 1. WWC Reviews of Individual Studies (RIS) Crawler

A web crawler for discovering and archiving What Works Clearinghouse (WWC) "Reviews of Individual Studies" pages.

**Status**: Step 1 complete - Discovery, fetching, and storage with full provenance

See: `crawler/` directory

### 2. ERIC API Scraper

A high-performance scraper for downloading all metadata and PDFs from the ERIC (Education Resources Information Center) database.

**Dataset**: 2.1M+ metadata records, ~450K-1M PDFs (~150-250 GB compressed)

See: `eric/` directory and [eric/README.md](eric/README.md)

## Features

- ✅ Asynchronous HTTP/2 fetching with `httpx`
- ✅ Intelligent RIS page detection with heuristic scoring
- ✅ SQLite-backed state management for resumable crawls
- ✅ Compressed HTML storage with zstandard
- ✅ Robots.txt compliance with per-host rate limiting
- ✅ Comprehensive JSONL index with rich metadata
- ✅ Optional Playwright fallback for JavaScript-heavy pages
- ✅ Dry-run mode for discovery without fetching
- ✅ Extensive CLI options for filtering and control

## Installation

```bash
# Install dependencies
pip install -e .

# For development (with tests)
pip install -e ".[dev]"
```

## Quick Start

### ERIC Scraper

Download all ERIC metadata and PDFs:

```bash
python -m eric.main \
  --out ./eric_data \
  --max-records 2200000 \
  --concurrency 10 \
  --rps 1.0
```

See [eric/README.md](eric/README.md) for full documentation.

### WWC RIS Crawler

Basic crawl with RIS-only filtering

```bash
python -m crawler.main \
  --seeds seeds.txt \
  --out ./wwc_ris_raw \
  --site-filter ies.ed.gov \
  --include-pattern "study|review" \
  --exclude-pattern "practice-guide|intervention-report|/pdf/" \
  --ris-only \
  --max-pages 1000 \
  --concurrency 4 \
  --rps 1.0
```

### Dry-run mode (discovery only)

```bash
python -m crawler.main \
  --seeds seeds.txt \
  --out ./wwc_test \
  --site-filter ies.ed.gov \
  --dry-run
```

### Resume a previous crawl

```bash
python -m crawler.main \
  --seeds seeds.txt \
  --out ./wwc_ris_raw \
  --resume \
  --ris-only
```

## CLI Reference

### Required Arguments

- `--seeds` - Seed URLs or path to newline-delimited file
- `--out` - Output directory for HTML, JSONL index, and state

### Optional Arguments

- `--site-filter` - Comma-separated domain whitelist (e.g., `ies.ed.gov`)
- `--include-pattern` - Comma-separated regex patterns to include
- `--exclude-pattern` - Comma-separated regex patterns to exclude
- `--max-pages` - Maximum pages to fetch (default: 50000)
- `--concurrency` - Number of concurrent workers (default: 8)
- `--rps` - Requests per second rate limit (default: 1.0)
- `--timeout` - Request timeout in seconds (default: 20)
- `--resume` - Resume from previous crawl state
- `--use-playwright` - Enable Playwright fallback for JS pages
- `--dry-run` - Discover URLs only, don't fetch bodies
- `--ris-only` - Only persist pages identified as RIS
- `--cache-ttl` - Cache TTL in seconds (default: 604800)
- `--verbose`, `-v` - Enable debug logging

## Output Structure

```
out/
├── html/
│   ├── ab/
│   │   └── ab123...789.html.zst
│   ├── cd/
│   │   └── cd456...012.html.zst
│   └── ...
├── index/
│   └── pages.jsonl.zst
├── state/
│   └── crawl.sqlite
└── logs/
    └── crawl.log
```

### JSONL Record Schema

Each line in `pages.jsonl.zst` is a JSON object:

```json
{
  "url": "https://ies.ed.gov/ncee/WWC/Study/91065",
  "final_url": "https://ies.ed.gov/ncee/WWC/Study/91065",
  "status": 200,
  "fetched_at": "2025-11-08T13:30:00Z",
  "content_type": "text/html; charset=utf-8",
  "content_hash": "sha256:abc123...",
  "bytes": 123456,
  "title": "WWC Review of Individual Studies - Time to Transfer",
  "text_len": 54321,
  "is_ris": true,
  "ris_detector": {
    "matched_rules": ["title_contains_ris", "wwc_standards_labels", "outcome_table_headers"],
    "score": 0.95,
    "standards_version_hint": "5.0"
  },
  "referrer": "https://ies.ed.gov/ncee/WWC/Search/Products?productType=3",
  "depth": 2,
  "robots_allowed": true,
  "error": null
}
```

## RIS Detection Algorithm

Pages are scored 0.0–1.0 using additive rules. Threshold for `is_ris=true` is ≥0.6.

### Positive Rules

1. **Title match** (+0.5) - Title contains "Review of Individual Studies"
2. **Heading match** (+0.4) - H1/H2 contains "Review of Individual Studies"
3. **WWC labels** (+0.25) - Contains "Meets WWC standards" or similar phrases
4. **Study indicators** (+0.2) - Has "WWC" + "Intervention Name:" or "Study Details"
5. **Table headers** (+0.25) - Contains outcome research table headers

### Negative Rules

6. **Explicit exclusion** (-0.6) - Labeled as "Intervention Report" or "Practice Guide"

### Standards Version Detection

Extracts version hints from text like "Version 5.0", "v4.1", etc.

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=crawler --cov-report=html

# Run specific test file
pytest tests/test_ris_detector.py -v
```

### Code Quality

```bash
# Lint with ruff
ruff check .

# Format with ruff
ruff format .
```

## Architecture

### Core Modules

- **`models.py`** - Pydantic schemas for configuration and data
- **`utils.py`** - URL normalization, hashing, text processing
- **`robots.py`** - Robots.txt parsing and caching
- **`parse.py`** - HTML extraction and RIS detection
- **`storage.py`** - Compressed HTML and JSONL persistence
- **`frontier.py`** - SQLite-backed URL queue and state
- **`fetch.py`** - HTTP client with retries and rate limiting
- **`main.py`** - CLI orchestrator and crawler loop

### Design Decisions

1. **Async-first**: Uses `asyncio` and `httpx` for I/O efficiency
2. **Compression**: HTML stored with zstandard for 5-10x space savings
3. **Content-addressable**: Files named by SHA-256 hash, sharded by prefix
4. **Idempotent**: Resumable crawls skip already-fetched content
5. **Respectful**: Honors robots.txt, rate limits, and crawl-delay

## Troubleshooting

### Empty output with --ris-only

Check RIS detection scores with `--dry-run` first. Adjust include/exclude patterns if needed.

### Rate limiting (429 errors)

Reduce `--rps` value or increase `--timeout`. Some sites may have stricter limits.

### Missing dependencies

```bash
pip install -e ".[dev]"
```

### Playwright browser not launching

```bash
playwright install chromium
```

## Next Steps (Step 2)

Step 1 produces raw HTML + metadata. Step 2 will:

- Parse effect sizes from tables
- Extract study details (design, sample, outcomes)
- Normalize data for analysis
- Export to structured formats (CSV, SQLite)

## License

This is an educational/research tool. Always respect website terms of service and rate limits.

## Contact

For issues or questions about the WWC data, visit [ies.ed.gov/ncee/wwc](https://ies.ed.gov/ncee/wwc).
