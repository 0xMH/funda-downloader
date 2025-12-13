#!/usr/bin/env python3
"""
Funda Property Media Downloader

Usage:
    python funda_download.py <funda_url> [output_directory]

Examples:
    python funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
    python funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/ ./my_photos
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from funda import FundaClient, MediaDownloader
from funda.parser import URLParser

logger = logging.getLogger(__name__)


def create_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    parser = argparse.ArgumentParser(
        prog="funda-download",
        description="Download all media from a Funda property listing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
  %(prog)s https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/ ./photos
  %(prog)s -v https://www.funda.nl/detail/huur/rotterdam/appartement-voorbeeld-456/87654321/
        """,
    )
    parser.add_argument("url", help="Funda listing URL")
    parser.add_argument(
        "output",
        nargs="?",
        help="Output directory (default: auto-generated from address)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    parser.add_argument(
        "--retries",
        type=int,
        default=3,
        help="Number of retries for failed downloads (default: 3)",
    )
    return parser


def save_listing_info(listing, output_dir: str) -> None:
    """Save listing information to JSON and description to text file."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    if listing.full_description:
        desc_path = output_path / "description.txt"
        desc_path.write_text(listing.full_description, encoding="utf-8")
        logger.info("  Saved %s", desc_path.name)

    json_path = output_path / "listing_info.json"
    json_path.write_text(
        json.dumps(listing.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("  Saved %s", json_path.name)


def main(argv: list[str] | None = None) -> int:
    """Main entry point for the CLI."""
    parser = create_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(message)s",
    )

    listing_id = URLParser.extract_listing_id(args.url)
    if not listing_id:
        logger.error("Could not extract listing ID from URL")
        logger.error("Expected: https://www.funda.nl/detail/koop/city/property-address/12345678/")
        return 1

    listing_type = URLParser.extract_listing_type(args.url)
    output_dir = args.output or f"funda_{URLParser.extract_address(args.url) or listing_id}"

    logger.info("Funda Media Downloader")
    logger.info("=" * 50)
    logger.debug("URL: %s", args.url)
    logger.debug("Listing ID: %s", listing_id)
    logger.debug("Type: %s", listing_type.value)
    logger.info("Output: %s", output_dir)

    try:
        with FundaClient() as client:
            logger.info("Fetching listing...")
            listing = client.get_listing(args.url)

            if listing.name:
                logger.info("Property: %s", listing.name)
            if listing.street_address:
                logger.info("Address: %s, %s", listing.street_address, listing.locality or "Unknown")
            if listing.price:
                logger.info("Price: €%s", f"{listing.price:,}")

            if not listing.media_ids:
                logger.error("No images found (captcha, removed listing, or unsupported URL)")
                return 1

            logger.info("Found %d files, downloading...", len(listing.media_ids))

            downloader = MediaDownloader(session=client.session, retries=args.retries)
            result = downloader.download_all(
                listing.media_ids,
                output_dir,
                progress_callback=lambda cur, tot, name, kb: logger.info(
                    "  [%d/%d] %s (%.1f KB)", cur, tot, name, kb
                ) if kb else logger.info("  [%d/%d] %s", cur, tot, name),
            )

            save_listing_info(listing, output_dir)

            logger.info("=" * 50)
            logger.info("Complete! Downloaded %d files to: %s", result.success_count, output_dir)
            logger.debug(
                "Photos: %d, Floor plans: %d, Documents: %d",
                result.stats.photos, result.stats.floorplans, result.stats.documents
            )

            if result.failure_count > 0:
                logger.warning("Failed: %d files", result.failure_count)
                return 1

    except (ValueError, RuntimeError) as e:
        logger.error("Error: %s", e)
        return 1
    except KeyboardInterrupt:
        logger.info("\nDownload interrupted by user.")
        return 130

    return 0


if __name__ == "__main__":
    sys.exit(main())
