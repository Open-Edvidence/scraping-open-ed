#!/usr/bin/env python3
"""
Analyze RIS page structure to understand what data can be extracted.
"""

import json
import zstandard as zstd
from pathlib import Path
from selectolax.parser import HTMLParser

def main():
    # Load JSONL index and find RIS study pages
    index_file = Path("individual_studies_html/index/pages.jsonl.zst")

    print("Loading JSONL index...")
    with open(index_file, 'rb') as f:
        dctx = zstd.ZstdDecompressor()
        decompressed = dctx.decompress(f.read()).decode('utf-8')
        records = []
        for line in decompressed.strip().split('\n'):
            if line:
                record = json.loads(line)
                if record['is_ris'] and '/Study/' in record['url']:
                    records.append(record)

    print(f"\nFound {len(records)} RIS study pages")
    print("\nSample RIS pages:")
    for i, record in enumerate(records[:5], 1):
        print(f"{i}. {record['url']}")
        print(f"   Score: {record['ris_detector']['score']:.2f}")
        print(f"   Matched rules: {', '.join(record['ris_detector']['matched_rules'])}")
        print(f"   Title: {record['title']}")
        print()

    # Analyze structure of first RIS page
    first_record = records[0]
    html_hash = first_record['content_hash'].split(':')[1]
    prefix = html_hash[:2]
    html_file = Path(f"individual_studies_html/html/{prefix}/{html_hash}.html.zst")

    print(f"\nAnalyzing structure of: {first_record['url']}")
    print(f"HTML file: {html_file}")

    if html_file.exists():
        with open(html_file, 'rb') as f:
            dctx = zstd.ZstdDecompressor()
            html_content = dctx.decompress(f.read()).decode('utf-8')

        tree = HTMLParser(html_content)

        # Find outcome domains
        print("\nOutcome Domains Found:")
        captions = tree.css('table.domain caption')
        for i, caption in enumerate(captions[:3], 1):  # Show first 3
            text = caption.text(strip=True)
            print(f"{i}. {text}")

        # Find findings tables
        print("\nFindings Tables:")
        tables = tree.css('table.domain')
        print(f"Found {len(tables)} outcome domain tables")

        if tables:
            # Analyze first table structure
            first_table = tables[0]
            headers = [th.text(strip=True) for th in first_table.css('thead th')]
            print(f"\nTable headers: {', '.join(headers)}")

            # Get first data row
            rows = first_table.css('tbody tr.full-samp')
            if rows:
                first_row = rows[0]
                print("\nFirst data row:")
                cells = first_row.css('td')
                for cell in cells[:7]:  # Show first 7 columns
                    label = cell.attributes.get('data-label', '')
                    value = cell.text(strip=True)[:50]  # Truncate long values
                    print(f"  {label}: {value}")

        # Find study design rating
        print("\nStudy Design Rating:")
        design_elements = tree.css('.review-details-list li')
        for elem in design_elements[:2]:
            text = elem.text(strip=True)
            if 'WWC standards' in text.lower():
                print(f"  {text[:100]}")

        # Find intervention name
        print("\nIntervention:")
        h1_elements = tree.css('h1')
        for h1 in h1_elements[:2]:
            text = h1.text(strip=True)
            if text and 'Search' not in text:
                print(f"  {text}")

    print("\n" + "="*80)
    print("Data Extraction Opportunities:")
    print("="*80)
    print("""
Step 2 Parser can extract:

1. Study Metadata:
   - Study ID (from URL)
   - Intervention name
   - Study design rating (WWC standards compliance)
   - Evidence tier (ESSA tier)

2. Outcome Domains:
   - Domain name (e.g., "General Literacy Achievement")
   - Domain-level significance characterization
   - Multiple domains per study

3. Findings (per outcome measure):
   - Outcome measure name
   - Comparison groups
   - Time period
   - Sample size and characteristics
   - Intervention mean
   - Comparison mean
   - Statistical significance (Yes/No)
   - Improvement index (numeric value)
   - Effect size (can be calculated from means if provided)
   - Evidence tier rating

4. Study Design:
   - Research design type (RCT, QED, etc.)
   - Attrition levels
   - Randomization method
   - WWC standards version used

Output format could be:
- CSV/TSV with one row per finding
- JSON with nested structure (study -> domains -> findings)
- SQL database with normalized tables
    """)

if __name__ == '__main__':
    main()
