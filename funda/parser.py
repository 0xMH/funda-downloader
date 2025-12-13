"""Parser for extracting globalId from Funda listing pages."""

import json
import re
from typing import Any

from funda.models import ListingType


class NuxtResolver:
    """Resolves index references in Nuxt.js embedded data arrays."""

    def __init__(self, data: list[Any]):
        self.data = data
        self.cache: dict[int, Any] = {}

    def resolve(self, val: Any) -> Any:
        """Recursively resolve index references to actual values."""
        # Skip Vue internal markers
        if isinstance(val, list) and len(val) >= 1 and val[0] in ('ShallowReactive', 'Reactive', 'Set'):
            return self.resolve(val[1]) if len(val) > 1 else None

        # Resolve integer indices
        if isinstance(val, int):
            if val < 0:  # -1 means null/not present
                return None
            if 0 <= val < len(self.data):
                if val in self.cache:
                    return self.cache[val]
                self.cache[val] = None  # Mark as visiting to handle cycles
                result = self.resolve(self.data[val])
                self.cache[val] = result
                return result

        # Resolve dicts
        if isinstance(val, dict):
            return {k: self.resolve(v) for k, v in val.items()}

        # Resolve lists
        if isinstance(val, list):
            return [self.resolve(item) for item in val]

        return val


class NuxtDataParser:
    """Parser for Nuxt.js embedded data in Funda pages.

    Used to extract globalId from HTML, which is needed to call the mobile API.
    """

    NUXT_DATA_PATTERN = re.compile(
        r'<script[^>]*id="__NUXT_DATA__"[^>]*>([^<]+)</script>', re.DOTALL
    )

    def __init__(self, page_source: str):
        self.page_source = page_source
        self._nuxt_data: list[Any] | None = None
        self._listing_data: dict[str, Any] | None = None

    @property
    def nuxt_data(self) -> list[Any] | None:
        """Raw Nuxt data array."""
        if self._nuxt_data is None:
            match = self.NUXT_DATA_PATTERN.search(self.page_source)
            if match:
                try:
                    self._nuxt_data = json.loads(match.group(1))
                except json.JSONDecodeError:
                    pass
        return self._nuxt_data

    @property
    def listing_data(self) -> dict[str, Any] | None:
        """Resolved cachedListingData_nl object."""
        if self._listing_data is None and self.nuxt_data:
            resolver = NuxtResolver(self.nuxt_data)
            for item in self.nuxt_data:
                if isinstance(item, dict) and 'cachedListingData_nl' in item:
                    self._listing_data = resolver.resolve(item['cachedListingData_nl'])
                    break
        return self._listing_data

    def extract_global_id(self) -> int | None:
        """Extract globalId needed for mobile API calls."""
        if self.listing_data and isinstance(self.listing_data, dict):
            return self.listing_data.get('globalId')
        return None


class URLParser:
    """Parser for Funda listing URLs."""

    LISTING_ID_PATTERN = re.compile(r"/(\d{7,8})/?(?:\?|$|#)")

    @classmethod
    def extract_listing_id(cls, url: str) -> str | None:
        match = cls.LISTING_ID_PATTERN.search(url)
        return match.group(1) if match else None

    @classmethod
    def extract_listing_type(cls, url: str) -> ListingType:
        if "/koop/" in url:
            return ListingType.KOOP
        elif "/huur/" in url:
            return ListingType.HUUR
        return ListingType.UNKNOWN
