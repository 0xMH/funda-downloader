"""HTTP client for Funda mobile API."""

import re

import requests

from funda.api import (
    LISTING_API_URL,
    LISTING_API_URL_BY_TINYID,
    SEARCH_API_URL,
    SEARCH_HEADERS,
    build_search_query,
    get_search_total,
    parse_api_response,
    parse_search_response,
)
from funda.models import ListingInfo


MOBILE_API_HEADERS = {
    "user-agent": "Dart/3.9 (dart:io)",
    "x-funda-app-platform": "android",
    "content-type": "application/json",
}


class FundaClient:
    """HTTP client for Funda mobile API.

    Uses funda.io APIs which work with simple requests (no curl_cffi needed).
    """

    TINYID_PATTERN = re.compile(r"/(\d{7,9})/?(?:\?|$|#)")

    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self._session: requests.Session | None = None

    @property
    def session(self) -> requests.Session:
        if self._session is None:
            self._session = requests.Session()
            self._session.headers.update(MOBILE_API_HEADERS)
        return self._session

    def close(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None

    def __enter__(self) -> "FundaClient":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def _extract_tiny_id(self, url: str) -> str:
        """Extract tinyId from a Funda URL."""
        if "funda.nl" not in url:
            raise ValueError(f"Not a Funda URL: {url}")
        match = self.TINYID_PATTERN.search(url)
        if not match:
            raise ValueError(f"Could not extract listing ID from URL: {url}")
        return match.group(1)

    def _fetch_api_data_by_global_id(self, global_id: int) -> dict:
        """Fetch listing data by globalId."""
        api_url = LISTING_API_URL.format(global_id=global_id)
        response = self.session.get(api_url, timeout=self.timeout)
        if response.status_code != 200:
            raise RuntimeError(f"API request failed (status {response.status_code})")
        return response.json()

    def _fetch_api_data_by_tiny_id(self, tiny_id: str) -> dict:
        """Fetch listing data by tinyId (from URL)."""
        api_url = LISTING_API_URL_BY_TINYID.format(tiny_id=tiny_id)
        response = self.session.get(api_url, timeout=self.timeout)
        if response.status_code != 200:
            raise RuntimeError(f"API request failed (status {response.status_code})")
        return response.json()

    def get_listing(self, url: str) -> ListingInfo:
        """Fetch a listing by its URL."""
        tiny_id = self._extract_tiny_id(url)
        api_data = self._fetch_api_data_by_tiny_id(tiny_id)
        return parse_api_response(url, api_data)

    def get_listing_by_id(self, global_id: int) -> ListingInfo:
        """Fetch a listing by its globalId."""
        api_data = self._fetch_api_data_by_global_id(global_id)
        address = api_data.get("AddressDetails", {})
        city = address.get("City", "").lower().replace(" ", "-")
        street = address.get("Title", "").lower().replace(" ", "-")
        tiny_id = api_data.get("Identifiers", {}).get("TinyId", global_id)
        offering = "koop" if api_data.get("OfferingType") == "Sale" else "huur"
        url = f"https://www.funda.nl/detail/{offering}/{city}/{street}/{tiny_id}/"
        return parse_api_response(url, api_data)

    def search(
        self,
        offering_type: str = "buy",
        location_ids: list[str] | None = None,
        price_min: int | None = None,
        price_max: int | None = None,
        floor_area_min: int | None = None,
        floor_area_max: int | None = None,
        page: int = 0,
        page_size: int = 15,
    ) -> tuple[list[dict], int]:
        """Search for listings using the mobile API.

        Args:
            offering_type: "buy" or "rent"
            location_ids: Location identifiers (e.g., ["amsterdam", "gemeente-amsterdam"])
            price_min: Minimum price
            price_max: Maximum price
            floor_area_min: Minimum floor area in m²
            floor_area_max: Maximum floor area in m²
            page: Page number (0-indexed)
            page_size: Results per page (max ~25)

        Returns:
            Tuple of (list of listing summaries, total count)
        """
        query = build_search_query(
            offering_type=offering_type,
            location_ids=location_ids,
            price_min=price_min,
            price_max=price_max,
            floor_area_min=floor_area_min,
            floor_area_max=floor_area_max,
            page=page,
            page_size=page_size,
        )

        try:
            response = requests.post(
                SEARCH_API_URL,
                headers=SEARCH_HEADERS,
                data=query,
                timeout=self.timeout,
            )
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Search request failed: {e}") from e

        if response.status_code != 200:
            raise RuntimeError(f"Search failed (status {response.status_code})")

        data = response.json()
        results = parse_search_response(data)
        total = get_search_total(data)

        return results, total
