"""Parser for extracting data from Funda listing pages."""

import json
import re
from typing import Any

from funda.models import (
    BrokerInfo,
    Coordinates,
    ListingInfo,
    ListingType,
    LocalInsights,
    ObjectInsights,
    Photo360,
)


class NuxtDataParser:
    """Parser for Nuxt.js embedded data in Funda pages."""

    MEDIA_ID_PATTERN = re.compile(r"^\d{3}/\d{3}/\d{3}$")
    NUXT_DATA_PATTERN = re.compile(
        r'<script[^>]*id="__NUXT_DATA__"[^>]*>([^<]+)</script>', re.DOTALL
    )
    JSON_LD_PATTERN = re.compile(
        r'<script type="application/ld\+json"[^>]*>([^<]+)</script>'
    )

    def __init__(self, page_source: str):
        self.page_source = page_source
        self._nuxt_data: list[Any] | None = None
        self._json_ld: dict[str, Any] | None = None

    @property
    def nuxt_data(self) -> list[Any] | None:
        """Lazily parse and return Nuxt data array."""
        if self._nuxt_data is None:
            self._nuxt_data = self._parse_nuxt_data()
        return self._nuxt_data

    @property
    def json_ld(self) -> dict[str, Any] | None:
        """Lazily parse and return JSON-LD structured data."""
        if self._json_ld is None:
            self._json_ld = self._parse_json_ld()
        return self._json_ld

    def _parse_nuxt_data(self) -> list[Any] | None:
        """Extract and parse Nuxt data from page source."""
        match = self.NUXT_DATA_PATTERN.search(self.page_source)
        if not match:
            return None

        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return None

    def _parse_json_ld(self) -> dict[str, Any] | None:
        """Extract and parse JSON-LD data from page source."""
        match = self.JSON_LD_PATTERN.search(self.page_source)
        if not match:
            return None

        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return None

    def _resolve_index(self, idx: Any) -> Any:
        """Resolve an index reference in Nuxt data array."""
        if self.nuxt_data and isinstance(idx, int) and 0 <= idx < len(self.nuxt_data):
            return self.nuxt_data[idx]
        return idx

    def extract_media_ids(self) -> list[str]:
        """Extract all media IDs from Nuxt data."""
        if not self.nuxt_data:
            return []

        media_ids = []
        photos_360_ids = set()

        # First pass: collect 360 photo IDs
        for item in self.nuxt_data:
            if isinstance(item, dict) and "legacyPhotos360" in item:
                photos_360_idx = item.get("legacyPhotos360")
                if photos_360_idx and photos_360_idx > 0:
                    photos_360 = self._resolve_index(photos_360_idx)
                    if isinstance(photos_360, dict) and "items" in photos_360:
                        items = self._resolve_index(photos_360.get("items"))
                        if items and isinstance(items, list):
                            for idx in items:
                                photo_item = self._resolve_index(idx)
                                if isinstance(photo_item, dict):
                                    photo_id = self._resolve_index(photo_item.get("id"))
                                    if photo_id:
                                        photos_360_ids.add(photo_id)

        # Second pass: collect media IDs excluding 360 photos
        for item in self.nuxt_data:
            if isinstance(item, str) and self.MEDIA_ID_PATTERN.match(item):
                if item not in photos_360_ids:
                    media_ids.append(item)

        return media_ids

    def extract_global_id(self) -> int | None:
        """Extract the listing global ID."""
        if not self.nuxt_data:
            return None

        # Look for structured listing object: {'globalId': 7828049, 'objectType': 'House', ...}
        for item in self.nuxt_data:
            if isinstance(item, dict) and "globalId" in item and "objectType" in item:
                global_id = self._resolve_index(item.get("globalId"))
                if isinstance(global_id, int):
                    return global_id
        return None

    def extract_description(self) -> str | None:
        """Extract the full property description."""
        if not self.nuxt_data:
            return None

        # Look for structured description object: {'title': 'Omschrijving', 'content': '...'}
        for item in self.nuxt_data:
            if isinstance(item, dict) and "title" in item and "content" in item:
                title = self._resolve_index(item.get("title"))
                if title == "Omschrijving":
                    return self._resolve_index(item.get("content"))
        return None

    def extract_price(self) -> int | None:
        """Extract the property price."""
        if not self.nuxt_data:
            return None

        # Look for structured price object: {'numericPrice': 1085000, 'sellingPrice': '...', ...}
        for item in self.nuxt_data:
            if isinstance(item, dict) and "numericPrice" in item and "sellingPrice" in item:
                price = self._resolve_index(item.get("numericPrice"))
                if isinstance(price, int) and price > 0:
                    return price
        return None

    def extract_characteristics(self) -> dict[str, Any]:
        """Extract property characteristics (kenmerken)."""
        kenmerken: dict[str, Any] = {}

        if not self.nuxt_data:
            return kenmerken

        for item in self.nuxt_data:
            if isinstance(item, dict) and "Label" in item and "Value" in item:
                label = self._resolve_index(item.get("Label"))
                value = self._resolve_index(item.get("Value"))

                if isinstance(label, str) and value is not None:
                    kenmerken[label] = value

        return kenmerken

    def extract_coordinates(self) -> Coordinates | None:
        """Extract property coordinates."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if isinstance(item, dict) and "lat" in item and "lng" in item and len(item) == 2:
                lat = self._resolve_index(item.get("lat"))
                lng = self._resolve_index(item.get("lng"))
                if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
                    return Coordinates(lat=float(lat), lng=float(lng))
        return None

    def extract_broker_info(self) -> BrokerInfo | None:
        """Extract broker information."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if (
                isinstance(item, dict)
                and "broker_id" in item
                and "broker_association" in item
                and "global_id" not in item
            ):
                return BrokerInfo(
                    id=self._resolve_index(item.get("broker_id")),
                    association=self._resolve_index(item.get("broker_association")),
                )
        return None

    def extract_local_insights(self) -> LocalInsights | None:
        """Extract neighborhood insights."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if (
                isinstance(item, dict)
                and "inhabitants" in item
                and "averageAskingPricePerM2" in item
            ):
                return LocalInsights(
                    city=self._resolve_index(item.get("city")),
                    neighbourhood=self._resolve_index(item.get("neighbourhood")),
                    inhabitants=self._resolve_index(item.get("inhabitants")),
                    families_with_children=self._resolve_index(item.get("familiesWithChildren")),
                    average_asking_price_per_m2=self._resolve_index(
                        item.get("averageAskingPricePerM2")
                    ),
                )
        return None

    def extract_object_insights(self) -> ObjectInsights | None:
        """Extract listing engagement insights."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if isinstance(item, dict) and "views" in item and "saves" in item and len(item) == 2:
                return ObjectInsights(
                    views=self._resolve_index(item.get("views")),
                    saves=self._resolve_index(item.get("saves")),
                )
        return None

    def extract_video_urls(self) -> list[str]:
        """Extract video URLs."""
        if not self.nuxt_data:
            return []

        video_urls = []
        for item in self.nuxt_data:
            if isinstance(item, dict) and "brochureUrl" in item and "virtualTour" in item:
                videos_idx = item.get("videos")
                if videos_idx and videos_idx > 0:
                    videos = self._resolve_index(videos_idx)
                    if isinstance(videos, dict) and "mediaBaseUrl" in videos:
                        base_url = self._resolve_index(videos.get("mediaBaseUrl"))
                        items = self._resolve_index(videos.get("items"))
                        if items and isinstance(items, list):
                            for idx in items:
                                video_item = self._resolve_index(idx)
                                if isinstance(video_item, dict):
                                    video_id = self._resolve_index(video_item.get("id"))
                                    if video_id and isinstance(base_url, str):
                                        watch_url = base_url.replace(
                                            "{id}/manifest/video.m3u8", f"{video_id}/watch"
                                        )
                                        video_urls.append(watch_url)
        return video_urls

    def extract_photos_360(self) -> list[Photo360]:
        """Extract 360-degree photo information."""
        if not self.nuxt_data:
            return []

        photos = []
        for item in self.nuxt_data:
            if isinstance(item, dict) and "brochureUrl" in item and "virtualTour" in item:
                photos360_idx = item.get("legacyPhotos360")
                if photos360_idx and photos360_idx > 0:
                    photos360 = self._resolve_index(photos360_idx)
                    if isinstance(photos360, dict) and "items" in photos360:
                        items = self._resolve_index(photos360.get("items"))
                        if items and isinstance(items, list):
                            for idx in items:
                                photo_item = self._resolve_index(idx)
                                if isinstance(photo_item, dict):
                                    name = self._resolve_index(photo_item.get("displayName"))
                                    photo_id = self._resolve_index(photo_item.get("id"))
                                    if photo_id:
                                        photos.append(Photo360(name=name, id=photo_id))
        return photos

    def extract_brochure_url(self) -> str | None:
        """Extract brochure PDF URL."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if isinstance(item, dict) and "brochureUrl" in item:
                brochure_idx = item.get("brochureUrl")
                if brochure_idx and brochure_idx > 0:
                    return self._resolve_index(brochure_idx)
        return None

    def extract_virtual_tour_url(self) -> str | None:
        """Extract virtual tour URL."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if isinstance(item, dict) and "virtualTour" in item:
                tour_idx = item.get("virtualTour")
                if tour_idx and tour_idx > 0:
                    return self._resolve_index(tour_idx)
        return None

    def extract_google_maps_url(self) -> str | None:
        """Extract Google Maps URL."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if isinstance(item, dict) and "googleMapsObjectUrl" in item:
                return self._resolve_index(item.get("googleMapsObjectUrl"))
        return None

    def extract_publication_date(self) -> str | None:
        """Extract publication date."""
        if not self.nuxt_data:
            return None

        for item in self.nuxt_data:
            if isinstance(item, dict) and "publicationDate" in item:
                pub_date = self._resolve_index(item.get("publicationDate"))
                if pub_date and pub_date != -1:
                    return pub_date
        return None

    def extract_open_house_dates(self) -> list[str]:
        """Extract open house dates."""
        if not self.nuxt_data:
            return []

        for item in self.nuxt_data:
            if isinstance(item, dict) and "openHouseDates" in item:
                dates = self._resolve_index(item.get("openHouseDates"))
                nvm_dates = self._resolve_index(item.get("nvmOpenHouseDates"))
                if dates and isinstance(dates, list):
                    return dates
                if nvm_dates and isinstance(nvm_dates, list):
                    return nvm_dates
        return []


class URLParser:
    """Parser for Funda listing URLs."""

    LISTING_ID_PATTERN = re.compile(r"/(\d{7,8})/?(?:\?|$|#)")
    ADDRESS_PATTERN = re.compile(
        r"/(?:huis|appartement|woonhuis|villa|penthouse|studio|kamer)-([^/]+)/\d+"
    )

    @classmethod
    def extract_listing_id(cls, url: str) -> str | None:
        """Extract the listing ID from a Funda URL."""
        match = cls.LISTING_ID_PATTERN.search(url)
        return match.group(1) if match else None

    @classmethod
    def extract_address(cls, url: str) -> str | None:
        """Extract address from Funda URL for folder naming."""
        match = cls.ADDRESS_PATTERN.search(url)
        return match.group(1).replace("-", "_") if match else None

    @classmethod
    def extract_listing_type(cls, url: str) -> ListingType:
        """Extract listing type (koop/huur) from URL."""
        if "/koop/" in url:
            return ListingType.KOOP
        elif "/huur/" in url:
            return ListingType.HUUR
        return ListingType.UNKNOWN

def parse_listing(url: str, page_source: str) -> ListingInfo:
    """Parse a Funda listing page and return structured listing information."""
    listing_type = URLParser.extract_listing_type(url)
    parser = NuxtDataParser(page_source)

    # Get listing ID from URL or fall back to globalId from page data
    listing_id = URLParser.extract_listing_id(url)
    if not listing_id:
        global_id = parser.extract_global_id()
        listing_id = str(global_id) if global_id else "unknown"

    # Extract basic info from JSON-LD
    name = None
    street_address = None
    locality = None
    json_ld_price = None

    if parser.json_ld:
        name = parser.json_ld.get("name")
        address = parser.json_ld.get("address", {})
        street_address = address.get("streetAddress")
        locality = address.get("addressLocality")
        offers = parser.json_ld.get("offers", {})
        try:
            json_ld_price = int(offers.get("price", 0)) or None
        except (ValueError, TypeError):
            pass

    # Build the listing info
    listing = ListingInfo(
        url=url,
        listing_id=listing_id,
        listing_type=listing_type,
        name=name,
        street_address=street_address,
        locality=locality,
        price=json_ld_price or parser.extract_price(),
        full_description=parser.extract_description(),
        characteristics=parser.extract_characteristics(),
        coordinates=parser.extract_coordinates(),
        broker=parser.extract_broker_info(),
        local_insights=parser.extract_local_insights(),
        object_insights=parser.extract_object_insights(),
        media_ids=parser.extract_media_ids(),
        video_urls=parser.extract_video_urls(),
        photos_360=parser.extract_photos_360(),
        brochure_url=parser.extract_brochure_url(),
        virtual_tour_url=parser.extract_virtual_tour_url(),
        google_maps_url=parser.extract_google_maps_url(),
        publication_date=parser.extract_publication_date(),
        open_house_dates=parser.extract_open_house_dates(),
        json_ld=parser.json_ld,
    )

    return listing
