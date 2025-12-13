#!/usr/bin/env python3
"""
Funda Property Media Downloader

Usage:
    python3 funda_download.py <funda_url> [output_directory]

Examples:
    python3 funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
    python3 funda_download.py https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/ ./my_photos

Requirements:
    pip3 install selenium requests
    Chrome browser installed
"""

import sys
import os
import re
import time
import json
import argparse
import requests

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.common.exceptions import WebDriverException
except ImportError:
    print("Error: selenium is required. Install with: pip3 install selenium")
    sys.exit(1)


def extract_listing_id(url):
    """Extract the listing ID from a Funda URL."""
    # Handle both 8-digit IDs and older formats
    match = re.search(r'/(\d{7,8})/?(?:\?|$|#)', url)
    if match:
        return match.group(1)
    return None


def extract_address(url):
    """Extract address from Funda URL for folder naming."""
    # Support various property types
    match = re.search(r'/(?:huis|appartement|woonhuis|villa|penthouse|studio|kamer)-([^/]+)/\d+', url)
    if match:
        return match.group(1).replace('-', '_')
    return None


def extract_listing_type(url):
    """Extract listing type (koop/huur) from URL."""
    if '/koop/' in url:
        return 'koop'
    elif '/huur/' in url:
        return 'huur'
    return 'unknown'


def get_chrome_driver(headless=True):
    """Create and return a configured Chrome WebDriver."""
    chrome_options = Options()

    if headless:
        chrome_options.add_argument('--headless=new')

    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--disable-dev-shm-usage')
    chrome_options.add_argument('--disable-gpu')
    chrome_options.add_argument('--window-size=1920,1080')
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option('excludeSwitches', ['enable-automation'])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    chrome_options.add_argument('--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

    try:
        driver = webdriver.Chrome(options=chrome_options)
        # Additional stealth settings
        driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': '''
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                })
            '''
        })
        return driver
    except WebDriverException as e:
        print(f"Error: Could not start Chrome WebDriver: {e}")
        print("\nMake sure Chrome browser is installed.")
        print("ChromeDriver should be automatically managed by Selenium 4.6+")
        sys.exit(1)


def parse_nuxt_data(page_source):
    """Extract listing data from Nuxt's embedded JSON data."""
    nuxt_match = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>([^<]+)</script>', page_source, re.DOTALL)
    if not nuxt_match:
        return None

    try:
        data = json.loads(nuxt_match.group(1))
    except json.JSONDecodeError:
        return None

    result = {
        'media_ids': [],
        'description': None,
        'price': None,
    }

    # Extract all data from the flat array
    for item in data:
        # Media IDs (format: 222/117/001)
        if isinstance(item, str) and re.match(r'^\d{3}/\d{3}/\d{3}$', item):
            result['media_ids'].append(item)
        # Description (long text)
        elif isinstance(item, str) and len(item) > 1000 and result['description'] is None:
            result['description'] = item
        # Price (7-digit number in typical Dutch house price range)
        elif isinstance(item, int) and 50000 < item < 50000000 and result['price'] is None:
            result['price'] = item

    return result


def get_listing_info(driver, url, verbose=False):
    """Get listing information from Nuxt embedded data."""
    driver.get(url)
    time.sleep(8)

    page_source = driver.page_source

    # Check for captcha/block page
    if 'Je bent bijna' in page_source and 'recaptcha' in page_source.lower():
        if verbose:
            print("Warning: Captcha page detected. Waiting and retrying...")
        time.sleep(5)
        driver.refresh()
        time.sleep(8)
        page_source = driver.page_source

        if 'Je bent bijna' in page_source:
            print("Warning: Still seeing captcha page. Results may be incomplete.")

    info = {'url': url}

    # Extract data from Nuxt embedded JSON
    nuxt_data = parse_nuxt_data(page_source)

    # Extract JSON-LD data (contains structured property data)
    json_ld_match = re.search(r'<script type="application/ld\+json"[^>]*>([^<]+)</script>', page_source)
    if json_ld_match:
        try:
            json_ld_data = json.loads(json_ld_match.group(1))
            info['json_ld'] = json_ld_data
        except json.JSONDecodeError:
            pass

    # Get description from Nuxt data
    if nuxt_data and nuxt_data['description']:
        info['full_description'] = nuxt_data['description']

    return info, page_source, nuxt_data


def save_listing_info(info, output_dir):
    """Save listing information to JSON and description to text file."""
    # Save full description to separate text file
    if 'full_description' in info:
        desc_filepath = os.path.join(output_dir, 'description.txt')
        with open(desc_filepath, 'w', encoding='utf-8') as f:
            f.write(info['full_description'])

    # Save JSON (without full_description since it's in separate file)
    json_info = {k: v for k, v in info.items() if k != 'full_description'}
    filepath = os.path.join(output_dir, 'listing_info.json')
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(json_info, f, indent=2, ensure_ascii=False)
    return filepath


def collect_image_ids(nuxt_data, verbose=False):
    """Collect all image IDs from Nuxt embedded data."""
    if not nuxt_data or not nuxt_data['media_ids']:
        return [], None

    media_ids = nuxt_data['media_ids']

    if verbose:
        print(f"  Found {len(media_ids)} media files in page data")

    # Determine the main folder (most common prefix)
    folder_counts = {}
    for img_id in media_ids:
        folder = '/'.join(img_id.split('/')[:2])
        folder_counts[folder] = folder_counts.get(folder, 0) + 1

    main_folder = max(folder_counts, key=folder_counts.get) if folder_counts else None

    return media_ids, main_folder


def categorize_file(base_id, content_type, content):
    """Categorize a file based on its ID, content type, and content."""
    # Determine extension
    if 'pdf' in content_type:
        return 'floorplan', '.pdf'
    elif 'png' in content_type:
        # PNG files are often energy labels or maps
        return 'document', '.png'
    elif 'webp' in content_type:
        return 'photo', '.webp'
    else:
        return 'photo', '.jpg'


def download_images(image_ids, output_dir, verbose=False, retries=3):
    """Download all images to the output directory."""
    os.makedirs(output_dir, exist_ok=True)

    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
        'Accept-Language': 'nl-NL,nl;q=0.9,en-US;q=0.8,en;q=0.7',
        'Referer': 'https://www.funda.nl/',
        'Sec-Fetch-Dest': 'image',
        'Sec-Fetch-Mode': 'no-cors',
        'Sec-Fetch-Site': 'same-site',
    })

    downloaded = 0
    failed = 0
    stats = {'photo': 0, 'floorplan': 0, 'document': 0}

    # Sort image IDs for consistent ordering
    sorted_ids = sorted(image_ids)
    total = len(sorted_ids)

    print(f"\nDownloading {total} files...")

    for i, base_id in enumerate(sorted_ids, 1):
        # Try different URL patterns with retries
        urls_to_try = [
            f'https://cloud.funda.nl/valentina_media/{base_id}.jpg?options=width=2160',
            f'https://cloud.funda.nl/valentina_media/{base_id}.jpg',
            f'https://cloud.funda.nl/valentina_media/{base_id}.png',
            f'https://cloud.funda.nl/valentina_media/{base_id}.pdf',
        ]

        success = False
        last_error = None

        for attempt in range(retries):
            if success:
                break

            for url in urls_to_try:
                try:
                    response = session.get(url, timeout=30)
                    if response.status_code == 200 and len(response.content) > 1000:
                        content_type = response.headers.get('Content-Type', '')
                        category, ext = categorize_file(base_id, content_type, response.content)

                        # Create descriptive filename
                        id_part = base_id.replace('/', '_')
                        filename = f"{i:03d}_{id_part}{ext}"
                        filepath = os.path.join(output_dir, filename)

                        with open(filepath, 'wb') as f:
                            f.write(response.content)

                        size_kb = len(response.content) / 1024
                        stats[category] += 1

                        if verbose:
                            print(f"  [{i}/{total}] {filename} ({size_kb:.1f} KB) [{category}]")
                        else:
                            # Simple progress indicator
                            print(f"  [{i}/{total}] {filename} ({size_kb:.1f} KB)")

                        downloaded += 1
                        success = True
                        break
                except requests.RequestException as e:
                    last_error = e
                    continue

            if not success and attempt < retries - 1:
                if verbose:
                    print(f"  Retry {attempt + 1} for {base_id}")
                time.sleep(1)

        if not success:
            if verbose and last_error:
                print(f"  [{i}/{total}] Failed: {base_id} - {last_error}")
            else:
                print(f"  [{i}/{total}] Failed: {base_id}")
            failed += 1

    return downloaded, failed, stats


def main():
    parser = argparse.ArgumentParser(
        description='Download all media from a Funda property listing',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/
  %(prog)s https://www.funda.nl/detail/koop/amsterdam/huis-voorbeeldstraat-123/12345678/ ./photos
  %(prog)s -v https://www.funda.nl/detail/huur/rotterdam/appartement-voorbeeld-456/87654321/
        """
    )
    parser.add_argument('url', help='Funda listing URL')
    parser.add_argument('output', nargs='?', help='Output directory (default: auto-generated from address)')
    parser.add_argument('-v', '--verbose', action='store_true', help='Verbose output')
    parser.add_argument('--no-headless', action='store_true', help='Run browser in visible mode (for debugging)')
    parser.add_argument('--retries', type=int, default=3, help='Number of retries for failed downloads (default: 3)')

    args = parser.parse_args()

    # Validate URL
    if 'funda.nl' not in args.url:
        print("Error: Please provide a valid Funda URL")
        sys.exit(1)

    listing_id = extract_listing_id(args.url)
    if not listing_id:
        print("Error: Could not extract listing ID from URL")
        print("Expected URL format: https://www.funda.nl/detail/koop/city/property-address/12345678/")
        sys.exit(1)

    listing_type = extract_listing_type(args.url)

    # Determine output directory
    if args.output:
        output_dir = args.output
    else:
        address = extract_address(args.url) or listing_id
        output_dir = f"funda_{address}"

    print("Funda Media Downloader")
    print("=" * 50)
    print(f"URL: {args.url}")
    print(f"Listing ID: {listing_id}")
    print(f"Type: {listing_type}")
    print(f"Output: {output_dir}")
    print()

    # Initialize browser
    print("Starting browser...")
    driver = get_chrome_driver(headless=not args.no_headless)

    try:
        # Get listing info
        print("Loading listing page...")
        info, page_source, nuxt_data = get_listing_info(driver, args.url, verbose=args.verbose)

        if info and 'json_ld' in info:
            ld = info['json_ld']
            print(f"\nProperty: {ld.get('name', 'Unknown')}")
            address = ld.get('address', {})
            print(f"Address: {address.get('streetAddress', 'Unknown')}, {address.get('addressLocality', 'Unknown')}")
            price = ld.get('offers', {}).get('price', 'Unknown')
            if price != 'Unknown':
                try:
                    print(f"Price: €{int(price):,}")
                except (ValueError, TypeError):
                    print(f"Price: €{price}")

        # Collect all image IDs from Nuxt data
        print("\nExtracting media files...")
        image_ids, main_folder = collect_image_ids(nuxt_data, verbose=args.verbose)

        if not image_ids:
            print("\nError: No images found.")
            print("Possible reasons:")
            print("  - The page is blocked by captcha")
            print("  - The listing no longer exists")
            print("  - The URL format is not supported")
            sys.exit(1)

        print(f"Found {len(image_ids)} files in folder {main_folder}")

        # Download images
        downloaded, failed, stats = download_images(
            image_ids,
            output_dir,
            verbose=args.verbose,
            retries=args.retries
        )

        # Save listing info
        info_file = save_listing_info(info, output_dir)

        # Summary
        print()
        print("=" * 50)
        print(f"Complete! Downloaded {downloaded} files to: {output_dir}")
        print(f"Listing info saved to: {os.path.basename(info_file)}")

        if args.verbose and any(stats.values()):
            print(f"  Photos: {stats['photo']}, Floor plans: {stats['floorplan']}, Documents: {stats['document']}")

        if failed > 0:
            print(f"Failed: {failed} files")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\nDownload interrupted by user.")
        sys.exit(130)
    finally:
        driver.quit()


if __name__ == '__main__':
    main()
