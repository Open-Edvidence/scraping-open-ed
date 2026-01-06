"""Main CLI orchestrator for WWC RIS crawler."""

import argparse
import asyncio
import logging
import re
import sys
from pathlib import Path
from typing import Optional

from aiolimiter import AsyncLimiter
from rich.console import Console
from rich.logging import RichHandler
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn

from .fetch import Fetcher
from .frontier import Frontier
from .models import CrawlConfig, PageRecord, RISDetectorResult
from .parse import detect_ris_page, extract_links, extract_title, extract_visible_text
from .robots import RobotsCache
from .storage import Storage
from .utils import (
    compute_content_hash,
    get_domain,
    is_binary_url,
    normalize_url,
    utc_now,
)

console = Console()
logger = logging.getLogger(__name__)


class Crawler:
    """Main crawler orchestrator."""

    def __init__(self, config: CrawlConfig):
        self.config = config
        self.storage = Storage(config.output_dir)
        self.frontier = Frontier(
            self.storage.get_db_path(),
            resume=config.resume,
        )
        self.fetcher = Fetcher(
            timeout=config.timeout,
            use_playwright=config.use_playwright,
        )
        self.robots = RobotsCache()

        # Rate limiter (per-host, but simplified to global for now)
        # Use max_rate as int, time_period as float
        max_rate = max(1, int(config.rps))
        time_period = 1.0 / config.rps if config.rps > 0 else 1.0
        self.rate_limiter = AsyncLimiter(max_rate=max_rate, time_period=time_period)

        # Compile patterns
        self.include_pattern = None
        if config.include_pattern:
            self.include_pattern = re.compile(
                '|'.join(config.include_pattern.split(',')),
                re.IGNORECASE
            )

        self.exclude_pattern = None
        if config.exclude_pattern:
            self.exclude_pattern = re.compile(
                '|'.join(config.exclude_pattern.split(',')),
                re.IGNORECASE
            )

        # Counters
        self.pages_fetched = 0
        self.ris_pages_found = 0

    async def run(self):
        """Main crawl loop."""
        # Seed frontier
        await self._seed_frontier()

        if self.config.dry_run:
            await self._dry_run()
            return

        # Create worker tasks
        workers = [
            asyncio.create_task(self._worker(i))
            for i in range(self.config.concurrency)
        ]

        # Wait for all workers to complete
        await asyncio.gather(*workers)

        # Print summary before cleanup
        self._print_summary()

        # Cleanup
        await self.fetcher.close()
        self.frontier.close()

    async def _seed_frontier(self):
        """Load seeds into frontier."""
        logger.info(f"Loading seeds: {len(self.config.seeds)} URLs")

        for seed in self.config.seeds:
            self.frontier.enqueue(seed, referrer=None, depth=0, priority=10)

        console.print(f"[green]Seeded {len(self.config.seeds)} URLs")

    async def _dry_run(self):
        """Dry run mode: discover and score URLs without fetching."""
        console.print("[yellow]DRY RUN MODE: Discovering URLs only")

        discovered = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Discovering URLs...", total=None)

            while self.frontier.get_queue_size() > 0 and len(discovered) < self.config.max_pages:
                item = self.frontier.dequeue()
                if not item:
                    break

                url, referrer, depth = item
                discovered.append((url, depth))

                # Fetch and extract links (but don't store)
                try:
                    async with self.rate_limiter:
                        status, final_url, content, content_type = await self.fetcher.fetch(url)

                    if status == 200 and 'html' in content_type:
                        html = content.decode('utf-8', errors='ignore')
                        links = extract_links(html, final_url)

                        # Enqueue discovered links
                        for link in links:
                            if self._should_crawl(link, depth + 1):
                                self.frontier.enqueue(link, referrer=final_url, depth=depth + 1)

                        # Check RIS score
                        ris_result = detect_ris_page(html)
                        if ris_result.score >= 0.6:
                            console.print(
                                f"[green]✓ RIS (score={ris_result.score:.2f}) {url}"
                            )
                        else:
                            console.print(
                                f"[dim]  Not RIS (score={ris_result.score:.2f}) {url}"
                            )

                except Exception as e:
                    console.print(f"[red]✗ Error: {url}: {e}")

                progress.update(task, advance=1)

        console.print(f"[green]Discovered {len(discovered)} URLs")

    async def _worker(self, worker_id: int):
        """Worker task to fetch URLs from frontier."""
        while self.pages_fetched < self.config.max_pages:
            # Get next URL
            item = self.frontier.dequeue()
            if not item:
                # Queue empty, wait a bit for other workers
                await asyncio.sleep(0.5)
                if self.frontier.get_queue_size() == 0:
                    break
                continue

            url, referrer, depth = item

            try:
                await self._process_url(url, referrer, depth)
            except Exception as e:
                logger.error(f"Worker {worker_id} error processing {url}: {e}")
                self.frontier.mark_error(url, str(e), depth)

    async def _process_url(self, url: str, referrer: Optional[str], depth: int):
        """Fetch and process a single URL."""
        # Check robots.txt
        robots_allowed, crawl_delay = await self.robots.is_allowed(url)
        if not robots_allowed:
            logger.info(f"Blocked by robots.txt: {url}")
            self.frontier.mark_error(url, "robots_disallowed", depth)
            return

        # Apply additional delay if robots.txt specifies
        if crawl_delay and crawl_delay > (1.0 / self.config.rps):
            await asyncio.sleep(crawl_delay)

        # Fetch with rate limiting
        async with self.rate_limiter:
            try:
                status, final_url, content, content_type = await self.fetcher.fetch(url)
            except Exception as e:
                logger.warning(f"Fetch failed: {url}: {e}")
                self.frontier.mark_error(url, str(e), depth)
                return

        # Compute hash
        content_hash = compute_content_hash(content)

        # Mark as visited
        self.frontier.mark_visited(url, final_url, status, content_hash, depth)

        # Only process successful HTML responses
        if status != 200 or 'html' not in content_type.lower():
            logger.debug(f"Skipping non-HTML or error: {url} (status={status}, type={content_type})")
            return

        # Decode HTML
        html = content.decode('utf-8', errors='ignore')

        # Extract metadata
        title = extract_title(html)
        visible_text = extract_visible_text(html)

        # Detect RIS
        ris_result = detect_ris_page(html, title)
        is_ris = ris_result.score >= 0.6

        # If --ris-only and not RIS, skip storage
        if self.config.ris_only and not is_ris:
            logger.debug(f"Skipping non-RIS page: {url}")
            return

        # Store HTML
        if not self.config.dry_run:
            self.storage.write_html(content, content_hash)

        # Create and store page record
        record = PageRecord(
            url=url,
            final_url=final_url,
            status=status,
            fetched_at=utc_now(),
            content_type=content_type,
            content_hash=content_hash,
            bytes=len(content),
            title=title,
            text_len=len(visible_text),
            is_ris=is_ris,
            ris_detector=ris_result,
            referrer=referrer,
            depth=depth,
            robots_allowed=robots_allowed,
            error=None,
        )

        if not self.config.dry_run:
            self.storage.append_page_record(record)

        # Update counters
        self.pages_fetched += 1
        if is_ris:
            self.ris_pages_found += 1
            logger.info(f"RIS page found: {url} (score={ris_result.score:.2f})")

        # Extract and enqueue links
        if depth < 10:  # Max depth limit
            links = extract_links(html, final_url)
            for link in links:
                if self._should_crawl(link, depth + 1):
                    self.frontier.enqueue(link, referrer=final_url, depth=depth + 1)

    def _should_crawl(self, url: str, depth: int) -> bool:
        """Check if URL should be crawled."""
        # Skip binary URLs
        if is_binary_url(url):
            return False

        # Check site filter
        if self.config.site_filter:
            domain = get_domain(url)
            if not any(allowed in domain for allowed in self.config.site_filter):
                return False

        # Check include pattern
        if self.include_pattern:
            if not self.include_pattern.search(url):
                return False

        # Check exclude pattern
        if self.exclude_pattern:
            if self.exclude_pattern.search(url):
                return False

        return True

    def _print_summary(self):
        """Print crawl summary."""
        console.print("\n" + "=" * 60)
        console.print("[bold]CRAWL SUMMARY[/bold]")
        console.print("=" * 60)
        console.print(f"Pages fetched: {self.pages_fetched}")
        console.print(f"RIS pages found: {self.ris_pages_found}")
        console.print(f"Queue size: {self.frontier.get_queue_size()}")
        console.print(f"Visited: {self.frontier.get_visited_count()}")
        console.print(f"Errors: {self.frontier.get_error_count()}")
        console.print(f"\nOutput directory: {self.config.output_dir}")


def load_seeds(seeds_arg: list[str]) -> list[str]:
    """Load seeds from file paths or direct URLs."""
    seeds = []

    for arg in seeds_arg:
        # Check if it's a file path
        path = Path(arg)
        if path.is_file():
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        seeds.append(line)
        else:
            # Treat as direct URL
            seeds.append(arg)

    return seeds


def setup_logging(log_path: Path, verbose: bool = False):
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO

    # Console handler with rich
    console_handler = RichHandler(console=console, show_path=False)
    console_handler.setLevel(level)

    # File handler
    file_handler = logging.FileHandler(log_path)
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)

    # Configure root logger
    logging.basicConfig(
        level=level,
        handlers=[console_handler, file_handler],
    )


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="WWC Reviews of Individual Studies Crawler - Step 1"
    )

    # Required arguments
    parser.add_argument(
        '--seeds',
        required=True,
        nargs='+',
        help='Seed URLs or path to file with URLs (one per line)',
    )
    parser.add_argument(
        '--out',
        required=True,
        help='Output directory for raw HTML and JSONL index',
    )

    # Optional arguments
    parser.add_argument(
        '--site-filter',
        help='Comma-separated list of allowed domains (e.g., ies.ed.gov)',
    )
    parser.add_argument(
        '--include-pattern',
        help='Comma-separated regex patterns to include',
    )
    parser.add_argument(
        '--exclude-pattern',
        help='Comma-separated regex patterns to exclude',
    )
    parser.add_argument('--max-pages', type=int, default=50000)
    parser.add_argument('--concurrency', type=int, default=8)
    parser.add_argument('--rps', type=float, default=1.0, help='Requests per second')
    parser.add_argument('--timeout', type=int, default=20, help='Request timeout in seconds')
    parser.add_argument('--resume', action='store_true', help='Resume previous crawl')
    parser.add_argument('--use-playwright', action='store_true', help='Use Playwright fallback')
    parser.add_argument('--dry-run', action='store_true', help='Discover only, no fetching')
    parser.add_argument('--ris-only', action='store_true', help='Only store RIS pages')
    parser.add_argument('--cache-ttl', type=int, default=604800, help='Cache TTL in seconds')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose logging')

    args = parser.parse_args()

    # Load seeds
    seeds = load_seeds(args.seeds)
    if not seeds:
        console.print("[red]Error: No seeds provided")
        sys.exit(1)

    # Parse site filter
    site_filter = args.site_filter.split(',') if args.site_filter else []

    # Create config
    config = CrawlConfig(
        seeds=seeds,
        output_dir=args.out,
        site_filter=site_filter,
        include_pattern=args.include_pattern,
        exclude_pattern=args.exclude_pattern,
        max_pages=args.max_pages,
        concurrency=args.concurrency,
        rps=args.rps,
        timeout=args.timeout,
        resume=args.resume,
        use_playwright=args.use_playwright,
        dry_run=args.dry_run,
        ris_only=args.ris_only,
        cache_ttl=args.cache_ttl,
    )

    # Setup storage and logging
    storage = Storage(config.output_dir)
    setup_logging(storage.get_log_path(), args.verbose)

    # Print configuration
    console.print(f"[bold]WWC RIS Crawler - Step 1[/bold]")
    console.print(f"Seeds: {len(seeds)}")
    console.print(f"Output: {config.output_dir}")
    console.print(f"Max pages: {config.max_pages}")
    console.print(f"Concurrency: {config.concurrency}")
    console.print(f"RPS: {config.rps}")
    console.print(f"RIS only: {config.ris_only}")
    console.print()

    # Run crawler
    crawler = Crawler(config)
    asyncio.run(crawler.run())


if __name__ == '__main__':
    main()
