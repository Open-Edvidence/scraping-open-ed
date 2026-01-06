# ERIC API Scraper

A production-grade scraper to download all metadata and PDFs from the ERIC (Education Resources Information Center) database via the official API.

## Overview

This scraper downloads:
- **2.1M+ metadata records** from the ERIC API
- **~450K-1M PDFs** (full-text documents available via ERIC)

**Total storage:** ~150-250 GB (compressed with zstandard)

**Estimated time:** ~24-48 hours for complete dataset

## Features

- ✅ **Async architecture** with httpx for high performance
- ✅ **SQLite state management** for resumability
- ✅ **Zstandard compression** for metadata and PDFs (~5-10x space savings)
- ✅ **Content-addressable storage** for automatic PDF deduplication
- ✅ **Rate limiting** with adaptive backoff on 429 errors
- ✅ **Retry logic** with exponential backoff (3 attempts)
- ✅ **Progress tracking** with Rich progress bars
- ✅ **Two-phase execution**: Metadata collection → PDF downloads
- ✅ **Graceful error handling** for 404s, timeouts, and network issues

## Installation

No additional dependencies needed beyond the existing project dependencies:

```bash
cd /Users/jrosenb8/scraping-open-ed
# Dependencies already installed via main project
```

Required packages (from pyproject.toml):
- `httpx[http2]` - Async HTTP client
- `pydantic` - Data validation
- `zstandard` - Compression
- `aiolimiter` - Rate limiting
- `rich` - Progress bars and logging

## Quick Start

### Download All ERIC Metadata and PDFs

```bash
python -m eric.main \
  --out ./eric_data \
  --max-records 2200000 \
  --concurrency 10 \
  --rps 1.0
```

This will:
1. **Phase 1:** Fetch all 2.1M+ metadata records (~6-10 hours)
2. **Phase 2:** Download all available PDFs (~12-24 hours)

### Metadata Only (No PDFs)

```bash
python -m eric.main \
  --out ./eric_data \
  --max-records 2200000 \
  --rps 2.0 \
  --metadata-only
```

### PDFs Only (Skip Metadata)

```bash
python -m eric.main \
  --out ./eric_data \
  --concurrency 20 \
  --rps 1.0 \
  --skip-metadata \
  --resume
```

### Resume Interrupted Run

```bash
python -m eric.main \
  --out ./eric_data \
  --resume
```

## CLI Reference

### Required Arguments

| Argument | Description |
|----------|-------------|
| `--out` | Output directory for data |

### Optional Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--max-records` | 2,200,000 | Maximum records to fetch |
| `--concurrency` | 10 | Number of concurrent PDF download workers |
| `--rps` | 1.0 | Requests per second rate limit |
| `--timeout` | 30 | Request timeout in seconds |
| `--resume` | False | Resume from existing state |
| `--metadata-only` | False | Only fetch metadata, skip PDF downloads |
| `--skip-metadata` | False | Skip metadata fetch, only download PDFs from queue |
| `--compression-level` | 3 | Zstandard compression level (1-22) |
| `--rows-per-page` | 100 | Records per API request (max: 100) |
| `--verbose`, `-v` | False | Enable verbose logging |

## Output Structure

```
eric_data/
├── metadata/
│   └── eric_records.jsonl.zst          # Compressed JSONL (1.7M records ≈ 500MB-1GB)
├── pdfs/
│   ├── 02/
│   │   └── 02/
│   │       └── 026350...1b981f.pdf.zst # Content-addressable by SHA-256
│   ├── d1/
│   │   └── d1/
│   │       └── d1e39c...7db1f0.pdf.zst
│   └── by_id/                          # Symbolic links for easy lookup
│       ├── ED385997.pdf.zst -> ../../02/02/026350...pdf.zst
│       └── ED385998.pdf.zst -> ../../d1/d1/d1e39c...pdf.zst
├── state/
│   └── eric.sqlite                     # Resumability state
└── logs/
    └── eric_scraper.log                # Detailed logs
```

## Data Schema

### Metadata Record (JSONL)

Each line in `eric_records.jsonl.zst` is a JSON object:

```json
{
  "eric_record": {
    "id": "ED385997",
    "title": "Technology for the Nineties...",
    "author": ["Presperin, Jessica J., Ed."],
    "description": "This proceedings document...",
    "subject": ["Accessibility (for Disabled)", ...],
    "publicationtype": ["Books", "Collected Works - Proceedings"],
    "publicationdateyear": 1991,
    "language": ["English"],
    "issn": ["ISSN-0883-4741"],
    "publisher": "RESNA Press...",
    "isbn": ["ISBN-0-932101-29-1"],
    "peerreviewed": "F",
    "pdf_url": "https://files.eric.ed.gov/fulltext/ED385997.pdf"
  },
  "fetched_at": "2026-01-06T21:14:25Z",
  "content_hash": "sha256:abc123..."
}
```

### SQLite Database Tables

**metadata** - All fetched records
**pdf_queue** - PDFs to be downloaded
**pdf_downloads** - Downloaded PDFs with status
**errors** - Failed operations

## Monitoring Progress

### Real-time Progress

The scraper displays Rich progress bars showing:
- Current phase (Metadata / PDFs)
- Records processed / Total
- Success rate
- Time remaining

### Check Statistics

```bash
sqlite3 eric_data/state/eric.sqlite "
  SELECT
    (SELECT COUNT(*) FROM metadata) as total_metadata,
    (SELECT COUNT(*) FROM pdf_downloads WHERE status = 'success') as pdfs_downloaded,
    (SELECT COUNT(*) FROM pdf_downloads WHERE status = 'not_found') as pdfs_404,
    (SELECT COUNT(*) FROM pdf_queue) as pdfs_queued;
"
```

### View Logs

```bash
tail -f eric_data/logs/eric_scraper.log
```

## Performance Tuning

### Aggressive Settings (Faster, Higher Load)

```bash
python -m eric.main \
  --out ./eric_data \
  --concurrency 20 \
  --rps 2.0
```

**Pros:** ~2x faster
**Cons:** Higher chance of rate limiting (429 errors)

### Conservative Settings (Slower, Safer)

```bash
python -m eric.main \
  --out ./eric_data \
  --concurrency 5 \
  --rps 0.5
```

**Pros:** Lower chance of rate limiting
**Cons:** ~2x slower

### Recommended Production Settings

```bash
python -m eric.main \
  --out ./eric_data \
  --concurrency 10 \
  --rps 1.0 \
  --resume
```

## Error Handling

### 404 Errors (PDF Not Found)

**Expected behavior:** ~10-50% of records don't have PDFs available

**Handling:** Marked as "not_found" in database, don't retry

### 429 Errors (Rate Limiting)

**Automatic handling:** Exponential backoff with longer delays

**Manual adjustment:** Reduce `--rps` value

### Network Timeouts

**Automatic handling:** 3 retry attempts with exponential backoff

**Manual adjustment:** Increase `--timeout` value

### Interrupted Runs

**Use `--resume` flag** to continue from last checkpoint:

```bash
python -m eric.main --out ./eric_data --resume
```

## Validation

### Verify Metadata

```python
import zstandard as zstd
import json

with open('eric_data/metadata/eric_records.jsonl.zst', 'rb') as f:
    decompressor = zstd.ZstdDecompressor()
    data = decompressor.decompress(f.read())

for line in data.decode('utf-8').splitlines()[:5]:
    record = json.loads(line)
    print(record['eric_record']['id'], record['eric_record']['title'])
```

### Verify PDF

```python
import zstandard as zstd
from pathlib import Path

# Read PDF by ERIC ID
pdf_path = Path('eric_data/pdfs/by_id/ED385997.pdf.zst')

with open(pdf_path, 'rb') as f:
    decompressor = zstd.ZstdDecompressor()
    pdf_content = decompressor.decompress(f.read())

# Verify PDF header
assert pdf_content.startswith(b'%PDF-'), "Invalid PDF"
print(f"PDF size: {len(pdf_content):,} bytes")

# Write decompressed PDF
with open('test.pdf', 'wb') as f:
    f.write(pdf_content)
```

## API Documentation

See [eric/API_SPEC.md](API_SPEC.md) for detailed ERIC API documentation including:
- Endpoint URLs
- Query parameters
- Response structure
- Rate limits
- Pagination strategy

## Architecture

See implementation plan for detailed architecture:
- `/Users/jrosenb8/.claude/plans/valiant-squishing-toast.md`

### Key Components

| Module | Purpose |
|--------|---------|
| `models.py` | Pydantic schemas |
| `api_client.py` | Async API wrapper with pagination |
| `state_manager.py` | SQLite state for resumability |
| `storage.py` | Compressed JSONL and content-addressable PDFs |
| `pdf_downloader.py` | Async PDF fetcher with retries |
| `main.py` | Orchestrator and CLI |

## Troubleshooting

### "Cannot operate on a closed database"

**Cause:** Database closed prematurely
**Solution:** Fixed in latest version

### "HTTP/2 support not available"

**Cause:** `h2` package not installed
**Solution:** Falls back to HTTP/1.1 automatically (slower but works)

```bash
pip install httpx[http2]
```

### Slow downloads

**Cause:** Rate limiting too conservative
**Solution:** Increase `--rps` and `--concurrency`

### Many 404 errors

**Expected:** 10-50% of records don't have PDFs
**Action:** No action needed, this is normal

## License

This tool is for educational and research purposes. Always respect ERIC's terms of service.

## Contact

For ERIC database questions: [ies.ed.gov/ncee](https://ies.ed.gov/ncee)

For tool issues: See main repository README
