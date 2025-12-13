"""HTTP client for fetching Funda listing pages."""

from curl_cffi import requests

from funda.api import LISTING_API_URL, parse_api_response
from funda.models import ListingInfo
from funda.parser import NuxtDataParser, URLParser


class FundaClient:
    """HTTP client for fetching and parsing Funda listing pages.

    Uses HTML+API approach: fetches HTML to get globalId, then calls mobile API.
    """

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

    def _extract_global_id(self, page_source: str) -> int | None:
        """Extract globalId from HTML page source."""
        parser = NuxtDataParser(page_source)
        return parser.extract_global_id()

    def _fetch_api_data(self, global_id: int) -> dict:
        """Fetch listing data from the mobile API."""
        api_url = LISTING_API_URL.format(global_id=global_id)
        try:
            response = self.session.get(api_url, timeout=self.timeout)
        except requests.RequestException as e:
            raise RuntimeError(f"Failed to fetch API data: {e}") from e

        if response.status_code != 200:
            raise RuntimeError(f"API request failed (status {response.status_code})")

        return response.json()

    def get_listing(self, url: str) -> ListingInfo:
        """Fetch and parse a Funda listing using HTML+API approach."""
        page_source = self.fetch_page(url)

        global_id = self._extract_global_id(page_source)
        if not global_id:
            raise RuntimeError("Could not extract globalId from page")

        api_data = self._fetch_api_data(global_id)
        return parse_api_response(url, api_data)
