# Funda Downloader

A Python package to download all media (photos, floor plans, and documents) from [Funda.nl](https://www.funda.nl) property listings.

## Features

- Downloads all property photos in high resolution (2160px width)
- Downloads floor plans (PDF) and energy labels (PNG)
- Saves complete listing data to JSON (all structured data from Funda)
- Supports both **koop** (buy) and **huur** (rent) listings
- Handles various property types (huis, appartement, villa, penthouse, studio, etc.)
- Auto-generates output folder based on property address
- Retry logic for failed downloads
- Verbose mode for debugging
- Stealth mode to avoid bot detection
- Type hints throughout for IDE support
- Can be used as a library or command-line tool

## Requirements

- Python 3.11+ (tested with Python 3.14)

## Installation

```bash
# Clone the repository
git clone https://github.com/0xMH/funda-downloader.git
cd funda-downloader

# Install as a package
pip install -e .

# Or install dependencies only
pip install -r requirements.txt
```

## Usage

### Command Line

```bash
# Basic usage
python funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/

# Specify custom output directory
python funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/ ./my_photos

# Verbose mode - shows detailed progress
python funda_download.py -v https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
```

### As a Library

```python
from funda import FundaClient, MediaDownloader

# Fetch listing information
with FundaClient() as client:
    listing = client.get_listing("https://www.funda.nl/detail/koop/amsterdam/...")

    # Access listing data
    print(f"Property: {listing.name}")
    print(f"Price: {listing.price}")
    print(f"Address: {listing.street_address}, {listing.locality}")
    print(f"Media files: {len(listing.media_ids)}")

    # Access property characteristics
    for key, value in listing.characteristics.items():
        print(f"  {key}: {value}")

    # Download all media
    downloader = MediaDownloader(session=client.session)
    result = downloader.download_all(listing.media_ids, "output_folder")

    print(f"Downloaded {result.success_count} files")
    print(f"Failed: {result.failure_count}")
```

### Command Line Options

| Option | Description |
|--------|-------------|
| `url` | Funda listing URL (required) |
| `output` | Output directory (optional, auto-generated if not specified) |
| `-v, --verbose` | Show detailed progress and debug information |
| `--retries N` | Number of retry attempts for failed downloads (default: 3) |

### Example Output

```
Funda Media Downloader
==================================================
URL: https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
Listing ID: 12345678
Type: koop
Output: funda_voorbeeldstraat_123

Fetching listing...

Property: Voorbeeldstraat 123
Address: Voorbeeldstraat 123, Amsterdam
Price: €450,000

Found 25 files in folder 123/456

Downloading 25 files...
  [1/25] 001_123_456_001.jpg (512.3 KB)
  [2/25] 002_123_456_002.jpg (623.1 KB)
  ...

==================================================
Complete! Downloaded 25 files to: funda_voorbeeldstraat_123
Listing info saved to: listing_info.json
```

### Listing Info (listing_info.json)

The script saves the complete structured data from Funda, which includes all available property details:

```json
{
  "url": "https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/",
  "listing_id": "12345678",
  "listing_type": "koop",
  "name": "Voorbeeldstraat 123",
  "street_address": "Voorbeeldstraat 123",
  "locality": "Amsterdam",
  "price": 450000,
  "kenmerken": {
    "Woonoppervlakte": "120 m²",
    "Aantal kamers": "5",
    "Bouwjaar": "1930"
  },
  "coordinates": {
    "lat": 52.3676,
    "lng": 4.9041
  },
  "insights": {
    "views": 1234,
    "saves": 56
  },
  "json_ld": {
    "@context": "https://schema.org",
    "@type": "Residence",
    ...
  }
}
```

## Project Structure

```
funda-downloader/
├── funda_download.py  # CLI script
├── funda/             # Library package
│   ├── __init__.py    # Package exports
│   ├── client.py      # HTTP client for fetching pages
│   ├── downloader.py  # Media download functionality
│   ├── exceptions.py  # Custom exceptions
│   ├── models.py      # Data models (ListingInfo, etc.)
│   ├── parser.py      # HTML/JSON parsing
│   └── py.typed       # PEP 561 marker for type hints
└── pyproject.toml     # Package configuration
```

## How It Works

1. Uses curl_cffi with browser impersonation to fetch the listing page
2. Extracts property information from embedded Nuxt data and JSON-LD structured data
3. Collects all media IDs from the listing
4. Downloads images directly from Funda's CDN (`cloud.funda.nl`) at high resolution

## Supported Property Types

- Huis (House)
- Appartement (Apartment)
- Villa
- Penthouse
- Studio
- Kamer (Room)
- Woonhuis (Residential)

## Limitations

- Only works with Dutch Funda.nl listings
- May be affected by Funda's anti-bot measures (CAPTCHA) during high traffic
- Some listings may have restricted access
- 360 photos cannot be downloaded (they use a tiled format) - these will show as failed downloads, which is expected

## Troubleshooting

**CAPTCHA page detected:**
- Wait a few minutes and try again
- Try from a different IP address

**No images found:**
- Verify the listing URL is correct and the listing still exists
- Check if the listing has been removed or sold
- Try running with `-v` for more details

## Development

```bash
# Install with development dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Type checking
mypy funda

# Linting
ruff check funda
```

## Disclaimer

This tool is for personal use only. Please respect Funda's terms of service and do not use this tool for commercial purposes or to overload their servers. The downloaded images remain the property of the respective owners and real estate agents.

## License

MIT License - see [LICENSE](LICENSE) file for details.
