# Funda Downloader

A Python script to download all media (photos, floor plans, and documents) from [Funda.nl](https://www.funda.nl) property listings.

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

## Requirements

- Python 3.7+
- Chrome browser installed
- ChromeDriver (automatically managed by Selenium 4.6+)

## Installation

```bash
# Clone the repository
git clone https://github.com/0xMH/funda-downloader.git
cd funda-downloader

# Install dependencies
pip install -r requirements.txt
```

## Usage

```bash
# Basic usage - creates folder based on address
python funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/

# Specify custom output directory
python funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/ ./my_photos

# Verbose mode - shows detailed progress
python funda_download.py -v https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/

# Debug mode - run browser visibly
python funda_download.py --no-headless https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
```

### Command Line Options

| Option | Description |
|--------|-------------|
| `url` | Funda listing URL (required) |
| `output` | Output directory (optional, auto-generated if not specified) |
| `-v, --verbose` | Show detailed progress and debug information |
| `--no-headless` | Run browser in visible mode (useful for debugging) |
| `--retries N` | Number of retry attempts for failed downloads (default: 3) |

### Example Output

```
Funda Media Downloader
==================================================
URL: https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
Listing ID: 12345678
Type: koop
Output: funda_voorbeeldstraat_123

Starting browser...
Loading listing page...

Property: Voorbeeldstraat 123
Address: Voorbeeldstraat 123, Amsterdam
Price: €450,000

Scanning gallery for images...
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

The script saves the complete JSON-LD structured data from Funda, which includes all available property details:

```json
{
  "url": "https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/",
  "json_ld": {
    "@context": "https://schema.org",
    "@type": "Residence",
    "name": "Voorbeeldstraat 123",
    "description": "Short summary...",
    "address": {
      "@type": "PostalAddress",
      "streetAddress": "Voorbeeldstraat 123",
      "postalCode": "1234 AB",
      "addressLocality": "Amsterdam"
    },
    "offers": {
      "@type": "Offer",
      "price": 450000,
      "priceCurrency": "EUR"
    }
  },
  "full_description": "The complete property description written by the real estate agent..."
}
```

- `json_ld`: All structured data from Funda (schema.org format)
- `full_description`: The complete property description from the listing page

## How It Works

1. Uses Selenium with headless Chrome to load the Funda listing page
2. Applies stealth techniques to avoid bot detection
3. Extracts property information from JSON-LD structured data
4. Opens the photo gallery and navigates through all images using keyboard simulation
5. Collects all unique image IDs from the listing's media folder
6. Downloads images directly from Funda's CDN (`cloud.funda.nl`) at high resolution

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
- Requires Chrome browser to be installed
- May be affected by Funda's anti-bot measures (CAPTCHA) during high traffic
- Some listings may have restricted access

## Troubleshooting

**CAPTCHA page detected:**
- Wait a few minutes and try again
- Use `--no-headless` to see what's happening
- Try from a different IP address

**No images found:**
- Verify the listing URL is correct and the listing still exists
- Check if the listing has been removed or sold
- Try running with `-v` for more details

**ChromeDriver errors:**
- Make sure Chrome browser is installed
- Selenium 4.6+ automatically manages ChromeDriver
- If issues persist, manually install ChromeDriver matching your Chrome version

## Disclaimer

This tool is for personal use only. Please respect Funda's terms of service and do not use this tool for commercial purposes or to overload their servers. The downloaded images remain the property of the respective owners and real estate agents.

## License

MIT License - see [LICENSE](LICENSE) file for details.
