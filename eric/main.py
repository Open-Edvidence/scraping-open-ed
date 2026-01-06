"""Main CLI orchestrator for ERIC scraper."""

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from aiolimiter import AsyncLimiter
from rich.console import Console
from rich.logging import RichHandler
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeRemainingColumn

from .api_client import ERICAPIClient
from .models import ERICConfig, ERICStats
from .pdf_downloader import PDFDownloader
from .state_manager import ERICStateManager
from .storage import ERICStorage, compute_content_hash

console = Console()
logger = logging.getLogger(__name__)


class ERICScraper:
    """Main ERIC scraper orchestrator."""

    def __init__(self, config: ERICConfig):
        """
        Initialize scraper.

        Args:
            config: Configuration object
        """
        self.config = config
        self.storage = ERICStorage(config.output_dir, compression_level=config.compression_level)
        self.state = ERICStateManager(
            self.storage.get_db_path(),
            resume=config.resume,
        )
        self.api_client = ERICAPIClient(
            base_url=config.api_endpoint,
            timeout=config.timeout,
            max_retries=config.max_retries,
        )
        self.pdf_downloader = PDFDownloader(
            storage=self.storage,
            state=self.state,
            timeout=config.timeout,
            max_retries=config.max_retries,
        )

        # Rate limiter
        max_rate = max(1, int(config.rps))
        time_period = 1.0 / config.rps if config.rps > 0 else 1.0
        self.rate_limiter = AsyncLimiter(max_rate=max_rate, time_period=time_period)

        # Statistics
        self.start_time = datetime.now(timezone.utc)
        self.metadata_fetched = 0
        self.pdfs_queued = 0

    async def run(self):
        """Run scraper: Phase 1 (metadata) → Phase 2 (PDFs)."""
        try:
            # Store config
            self.state.set_config('start_time', self.start_time.isoformat())
            self.state.set_config('config', self.config.model_dump_json())

            console.print("[bold cyan]=" * 30)
            console.print("[bold cyan]ERIC API Scraper")
            console.print("[bold cyan]=" * 30)
            console.print(f"Output directory: {self.config.output_dir}")
            console.print(f"Max records: {self.config.max_records:,}")
            console.print(f"Concurrency: {self.config.concurrency}")
            console.print(f"Rate limit: {self.config.rps} RPS")
            console.print()

            # Phase 1: Fetch all metadata
            if not self.config.skip_metadata:
                await self.fetch_all_metadata()
            else:
                console.print("[yellow]Skipping metadata fetch (--skip-metadata)")

            # Phase 2: Download PDFs
            if not self.config.metadata_only:
                await self.download_all_pdfs()
            else:
                console.print("[yellow]Skipping PDF downloads (--metadata-only)")

            # Print final summary
            self.print_summary()

            # Cleanup
            await self.api_client.close()
            await self.pdf_downloader.close()
            self.state.close()

        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted by user")
            await self.cleanup()
            sys.exit(1)
        except Exception as e:
            console.print(f"\n[red]Error: {e}")
            logger.exception("Fatal error")
            await self.cleanup()
            sys.exit(1)

    async def fetch_all_metadata(self):
        """Phase 1: Fetch all ERIC metadata records."""
        console.print("\n[bold]Phase 1: Fetching Metadata[/bold]")

        # Get starting offset for resumability
        start_offset = self.state.get_metadata_count()
        if start_offset > 0:
            console.print(f"[yellow]Resuming from record {start_offset:,}")

        # Get total count
        try:
            total_count = await self.api_client.get_total_count()
            console.print(f"Total records in ERIC: {total_count:,}")
        except Exception as e:
            logger.error(f"Failed to get total count: {e}")
            total_count = self.config.max_records

        # Adjust max based on resume
        remaining = min(self.config.max_records, total_count) - start_offset

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(
                "Fetching metadata...",
                total=remaining
            )

            fetched_in_session = 0

            try:
                async for record in self.api_client.iter_all_records(
                    rows_per_page=self.config.rows_per_page,
                    max_records=self.config.max_records - start_offset,
                    start_offset=start_offset,
                ):
                    async with self.rate_limiter:
                        # Compute content hash
                        json_str = record.model_dump_json()
                        content_hash = compute_content_hash(json_str.encode('utf-8'))

                        # Save metadata
                        self.storage.append_metadata_record(record, content_hash)
                        self.state.save_metadata(record, content_hash)

                        # Enqueue PDF (we'll attempt all, let 404s fail naturally)
                        if record.pdf_url:
                            self.state.enqueue_pdf(record.id, record.pdf_url)
                            self.pdfs_queued += 1

                        fetched_in_session += 1
                        self.metadata_fetched = start_offset + fetched_in_session

                        # Update progress
                        progress.update(task, advance=1)

                        # Log every 1000 records
                        if fetched_in_session % 1000 == 0:
                            logger.info(
                                f"Progress: {self.metadata_fetched:,} metadata fetched, "
                                f"{self.pdfs_queued:,} PDFs queued"
                            )

            except Exception as e:
                logger.error(f"Error during metadata fetch: {e}")
                raise

        console.print(
            f"[green]✓ Fetched {fetched_in_session:,} metadata records "
            f"(total: {self.metadata_fetched:,})"
        )
        console.print(f"[green]✓ Queued {self.pdfs_queued:,} PDFs for download")

    async def download_all_pdfs(self):
        """Phase 2: Download all PDFs from queue."""
        console.print("\n[bold]Phase 2: Downloading PDFs[/bold]")

        queue_size = self.state.get_pdf_queue_size()

        if queue_size == 0:
            console.print("[yellow]No PDFs in queue")
            return

        console.print(f"PDFs in queue: {queue_size:,}")
        console.print(f"Workers: {self.config.concurrency}")

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            TimeRemainingColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(
                "Downloading PDFs...",
                total=queue_size
            )

            # Create worker tasks
            workers = [
                asyncio.create_task(self._pdf_worker(i, progress, task))
                for i in range(self.config.concurrency)
            ]

            # Wait for all workers to complete
            await asyncio.gather(*workers)

        stats = self.state.get_stats()
        console.print(
            f"[green]✓ Downloaded: {stats.pdfs_downloaded:,} "
            f"({stats.pdf_success_rate * 100:.1f}% success rate)"
        )
        console.print(f"[yellow]  Not found (404): {stats.pdfs_not_found:,}")
        if stats.pdfs_error > 0:
            console.print(f"[red]  Errors: {stats.pdfs_error:,}")

    async def _pdf_worker(self, worker_id: int, progress: Progress, task_id):
        """
        Worker task for downloading PDFs with progress updates.

        Args:
            worker_id: Worker identifier
            progress: Rich Progress instance
            task_id: Progress task ID
        """
        while True:
            # Dequeue next PDF
            item = self.state.dequeue_pdf()

            if not item:
                # Queue is empty
                await asyncio.sleep(0.5)

                # Double-check
                if self.state.get_pdf_queue_size() == 0:
                    break

                continue

            eric_id, pdf_url = item

            try:
                # Apply rate limiting
                async with self.rate_limiter:
                    await self.pdf_downloader.download_pdf(eric_id, pdf_url)

                # Update progress
                progress.update(task_id, advance=1)

            except Exception as e:
                logger.error(f"Worker {worker_id} error downloading {eric_id}: {e}")
                self.state.mark_error(eric_id, 'pdf_download', str(e))
                progress.update(task_id, advance=1)

    def print_summary(self):
        """Print final statistics."""
        stats = self.state.get_stats()
        end_time = datetime.now(timezone.utc)
        duration = end_time - self.start_time

        console.print("\n" + "=" * 60)
        console.print("[bold]ERIC SCRAPER SUMMARY[/bold]")
        console.print("=" * 60)

        # Time
        console.print(f"Started: {self.start_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        console.print(f"Finished: {end_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        console.print(f"Duration: {duration}")
        console.print()

        # Metadata
        console.print(f"Total metadata records: {stats.total_metadata:,}")
        metadata_size_mb = self.storage.get_metadata_size() / (1024 * 1024)
        console.print(f"Metadata file size: {metadata_size_mb:.1f} MB")
        console.print()

        # PDFs
        console.print(f"PDFs downloaded: {stats.pdfs_downloaded:,}")
        console.print(f"PDFs not found (404): {stats.pdfs_not_found:,}")
        console.print(f"PDFs failed: {stats.pdfs_error:,}")
        console.print(f"PDFs in queue: {stats.pdfs_queued:,}")

        if stats.pdfs_attempted > 0:
            console.print(f"PDF success rate: {stats.pdf_success_rate * 100:.1f}%")

        pdf_count = self.storage.get_pdf_count()
        total_pdf_size = self.storage.get_total_pdf_size()
        total_pdf_size_gb = total_pdf_size / (1024 * 1024 * 1024)
        console.print(f"PDF files on disk: {pdf_count:,}")
        console.print(f"Total PDF size: {total_pdf_size_gb:.2f} GB (compressed)")
        console.print()

        # Errors
        if stats.errors > 0:
            console.print(f"[red]Total errors: {stats.errors:,}")
            console.print()

        # Output
        console.print(f"Output directory: {self.config.output_dir}")
        console.print(f"Database: {self.storage.get_db_path()}")
        console.print(f"Logs: {self.storage.get_log_path()}")

    async def cleanup(self):
        """Cleanup resources."""
        try:
            await self.api_client.close()
        except Exception:
            pass

        try:
            await self.pdf_downloader.close()
        except Exception:
            pass

        try:
            self.state.close()
        except Exception:
            pass


def setup_logging(verbose: bool = False):
    """Setup logging with Rich handler."""
    level = logging.DEBUG if verbose else logging.INFO

    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=[
            RichHandler(
                console=console,
                show_time=True,
                show_path=False,
                markup=True,
            )
        ],
    )

    # Suppress noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="ERIC API Scraper - Download metadata and PDFs from ERIC database"
    )

    # Required arguments
    parser.add_argument(
        "--out",
        type=str,
        required=True,
        help="Output directory for data",
    )

    # Optional arguments
    parser.add_argument(
        "--max-records",
        type=int,
        default=2_200_000,
        help="Maximum records to fetch (default: 2,200,000)",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=10,
        help="Number of concurrent PDF download workers (default: 10)",
    )
    parser.add_argument(
        "--rps",
        type=float,
        default=1.0,
        help="Requests per second rate limit (default: 1.0)",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Request timeout in seconds (default: 30)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing state",
    )
    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Only fetch metadata, skip PDF downloads",
    )
    parser.add_argument(
        "--skip-metadata",
        action="store_true",
        help="Skip metadata fetch, only download PDFs from queue",
    )
    parser.add_argument(
        "--compression-level",
        type=int,
        default=3,
        choices=range(1, 23),
        help="Zstandard compression level 1-22 (default: 3)",
    )
    parser.add_argument(
        "--rows-per-page",
        type=int,
        default=100,
        choices=range(1, 101),
        help="Records per API request (default: 100)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose logging",
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging(verbose=args.verbose)

    # Create config
    config = ERICConfig(
        output_dir=args.out,
        max_records=args.max_records,
        concurrency=args.concurrency,
        rps=args.rps,
        timeout=args.timeout,
        resume=args.resume,
        metadata_only=args.metadata_only,
        skip_metadata=args.skip_metadata,
        compression_level=args.compression_level,
        rows_per_page=args.rows_per_page,
        verbose=args.verbose,
    )

    # Create and run scraper
    scraper = ERICScraper(config)

    try:
        asyncio.run(scraper.run())
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user")
        sys.exit(1)


if __name__ == "__main__":
    main()
