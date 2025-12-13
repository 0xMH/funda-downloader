"""HTTP client for fetching Funda listing pages."""

from curl_cffi import requests

from funda.models import ListingInfo
from funda.parser import URLParser, parse_listing


class FundaClient:
    """HTTP client for fetching and parsing Funda listing pages."""

    CAPTCHA_INDICATORS = ("Je bent bijna", "recaptcha")
    DEFAULT_TIMEOUT = 30

    def __init__(self, timeout: int = DEFAULT_TIMEOUT):
        self.timeout = timeout
        self._session: requests.Session | None = None

    @property
    def session(self) -> requests.Session:
        """Lazily create and return a configured session."""
        if self._session is None:
            self._session = requests.Session(impersonate="chrome")
        return self._session

    def close(self) -> None:
        """Close the HTTP session."""
        if self._session is not None:
            self._session.close()
            self._session = None

    def __enter__(self) -> "FundaClient":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def _validate_url(self, url: str) -> str:
        """Validate and return the listing ID from a Funda URL."""
        if "funda.nl" not in url:
            raise ValueError(f"Not a Funda URL: {url}")

        listing_id = URLParser.extract_listing_id(url)
        if not listing_id:
            raise ValueError(f"Could not extract listing ID from URL: {url}")
        return listing_id

    def _check_for_captcha(self, page_source: str) -> None:
        """Check if the page contains a captcha challenge."""
        if self.CAPTCHA_INDICATORS[0] in page_source and self.CAPTCHA_INDICATORS[1] in page_source.lower():
            raise RuntimeError("Captcha detected. Try again later or from a different IP.")

    def fetch_page(self, url: str) -> str:
        """Fetch a Funda listing page."""
        self._validate_url(url)

        try:
            response = self.session.get(url, timeout=self.timeout)
        except requests.RequestException as e:
            raise RuntimeError(f"Failed to fetch page: {e}") from e

        if response.status_code != 200:
            raise RuntimeError(f"Failed to fetch page (status {response.status_code})")

        self._check_for_captcha(response.text)
        return response.text

    def get_listing(self, url: str) -> ListingInfo:
        """Fetch and parse a Funda listing."""
        page_source = self.fetch_page(url)
        return parse_listing(url, page_source)
