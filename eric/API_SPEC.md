# ERIC API Specification

**Discovered:** 2026-01-06
**API Endpoint:** `https://api.ies.ed.gov/eric/`

## Database Statistics

- **Total Records:** 2,110,834 (as of 2026-01-06)
- **Records with PDFs:** ~450,000 estimated (needs verification during scraping)

## API Endpoint

**Base URL:** `https://api.ies.ed.gov/eric/`

### Query Parameters

| Parameter | Required | Description | Example |
|-----------|----------|-------------|---------|
| `search` | Yes | Search query | `*` (all records) |
| `start` | No | Pagination offset (0-indexed) | `0`, `100`, `1000` |
| `rows` | No | Results per page (default: 10, max: 100) | `100` |
| `format` | No | Response format | `json` |
| `fl` | No | Field list to return | `*` (all fields) |

### Example Query

```bash
curl "https://api.ies.ed.gov/eric/?search=*&start=0&rows=100&format=json"
```

## Response Structure

```json
{
  "response": {
    "numFound": 2110834,
    "start": 0,
    "numFoundExact": true,
    "docs": [
      {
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
        "peerreviewed": "F"
      },
      ...
    ]
  }
}
```

### Response Fields

Available fields in each record:

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `id` | string | ERIC ID (unique identifier) | `"ED385997"`, `"EJ1324639"` |
| `title` | string | Document title | `"Technology for the Nineties..."` |
| `author` | list[string] | Authors (may be missing) | `["Smith, John", "Doe, Jane"]` |
| `description` | string | Abstract/summary | `"This paper examines..."` |
| `subject` | list[string] | Subject descriptors/keywords | `["Mathematics", "Education"]` |
| `publicationtype` | list[string] | Type of publication | `["Journal Articles", "Reports"]` |
| `publicationdateyear` | integer | Year published | `1991`, `2020` |
| `language` | list[string] | Language(s) | `["English"]` |
| `issn` | list[string] | ISSN (may be missing) | `["ISSN-0883-4741"]` |
| `isbn` | list[string] | ISBN (may be missing) | `["ISBN-0-932101-29-1"]` |
| `publisher` | string | Publisher info (may be missing) | `"RESNA Press..."` |
| `peerreviewed` | string | Peer review status | `"T"` (true) or `"F"` (false) |

**Note:** Not all fields are present in all records. Handle missing fields gracefully.

## PDF Download Pattern

### Direct PDF URL Construction

PDFs are available at a predictable URL pattern:

```
https://files.eric.ed.gov/fulltext/{ERIC_ID}.pdf
```

**Examples:**
- `https://files.eric.ed.gov/fulltext/ED385997.pdf` (exists, 200 OK)
- `https://files.eric.ed.gov/fulltext/EJ1324639.pdf` (does not exist, 404)

### Full-Text Availability

**Key Finding:** The API response does NOT include a field indicating whether a PDF is available.

**Strategy:** For each record, attempt to download the PDF using the pattern above:
- **HTTP 200:** PDF exists, download and save
- **HTTP 404:** PDF does not exist, mark as "not_found" in database
- **Other errors:** Retry with exponential backoff

Based on sample testing:
- Records starting with `ED` prefix: ~60-80% have PDFs
- Records starting with `EJ` prefix: ~30-50% have PDFs

## Pagination Strategy

To fetch all records:

1. Start with `start=0, rows=100`
2. Parse `numFound` from first response to get total count
3. Increment `start` by `rows` for each subsequent request
4. Continue until `start >= numFound`

**Total Pages:** ~21,108 pages (2,110,834 records ÷ 100 rows/page)

### Example Pagination

```python
start = 0
rows = 100
total = None

while True:
    response = fetch_api(start=start, rows=rows)
    total = response['response']['numFound']

    for doc in response['response']['docs']:
        process_record(doc)

    start += rows
    if start >= total:
        break
```

## Rate Limiting

**No explicit rate limits documented**, but follow best practices:

- **Start conservative:** 1 request per second (RPS)
- **Monitor for 429 errors:** "Too Many Requests"
- **Implement adaptive limiting:** Slow down on 429s, speed up on sustained success
- **Respect the service:** This is a public education database

### Recommended Settings

- **Initial RPS:** 1.0
- **Max concurrency:** 5-10 workers for metadata, 10-20 for PDFs
- **Timeout:** 30 seconds for API calls, 60 seconds for PDF downloads
- **Retry logic:** 3 attempts with exponential backoff (2^attempt seconds)
- **Don't retry:** 4xx errors (except 429)

## Error Handling

### API Errors

```json
{
  "error": {
    "metadata": ["error-class", "org.apache.solr.common.SolrException"],
    "msg": "undefined field fulltext",
    "code": 400
  }
}
```

**Common Errors:**
- **400:** Bad request (invalid parameters)
- **429:** Rate limit exceeded (implement backoff)
- **500:** Server error (retry with backoff)
- **503:** Service unavailable (retry with longer backoff)

### PDF Download Errors

- **404:** PDF does not exist (mark as "not_found", don't retry)
- **403:** Access forbidden (rare, log for investigation)
- **Timeout:** Network issue (retry with backoff)
- **Connection errors:** Network issue (retry with backoff)

## Implementation Notes

### Two-Phase Approach

**Phase 1: Metadata Collection**
- Query API with pagination
- Store all metadata in compressed JSONL
- Track in SQLite `metadata` table
- Populate `pdf_queue` for all records (we'll attempt all IDs)
- **Estimated time:** ~6 hours at 1 RPS (21,108 API calls ÷ 3600 seconds/hour)

**Phase 2: PDF Downloads**
- Process `pdf_queue` with concurrent workers
- Attempt download for each ERIC ID
- Handle 404s gracefully (mark as "not_found")
- Store successful PDFs in content-addressable storage
- **Estimated time:** Variable depending on success rate
  - If 50% have PDFs (~1M PDFs): ~27 hours at 10 concurrent workers @ 1 RPS each

### Data Validation

```python
# Validate ERIC ID format
assert id.startswith('ED') or id.startswith('EJ'), f"Invalid ERIC ID: {id}"

# PDF URL construction
pdf_url = f"https://files.eric.ed.gov/fulltext/{id}.pdf"

# PDF validation
assert content.startswith(b'%PDF-'), f"Invalid PDF header: {id}"
assert len(content) > 1024, f"PDF too small: {id}"
```

## Testing Queries

```bash
# Get total count
curl -s "https://api.ies.ed.gov/eric/?search=*&start=0&rows=1&format=json" | jq '.response.numFound'

# Get first 100 records
curl -s "https://api.ies.ed.gov/eric/?search=*&start=0&rows=100&format=json" | jq .

# Get records 1000-1099
curl -s "https://api.ies.ed.gov/eric/?search=*&start=1000&rows=100&format=json" | jq .

# Test specific fields
curl -s "https://api.ies.ed.gov/eric/?search=*&start=0&rows=1&fl=id,title,author&format=json" | jq .

# Test PDF availability
curl -I "https://files.eric.ed.gov/fulltext/ED385997.pdf"  # Should return 200
curl -I "https://files.eric.ed.gov/fulltext/INVALID123.pdf"  # Should return 404
```

## Future Considerations

1. **Field Selection:** Currently fetching all fields (`fl=*`). Could optimize by selecting only needed fields to reduce bandwidth.

2. **Search Filtering:** Could filter by publication year, peer-reviewed status, etc. to reduce dataset size if needed.

3. **Incremental Updates:** Once initial download is complete, could query for records added after a certain date to keep dataset current.

4. **PDF Availability Heuristics:** After collecting statistics, could develop heuristics to predict which records likely have PDFs (e.g., publication type, year, ID prefix) to optimize download attempts.
