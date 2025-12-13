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
    """Parser for Nuxt.js embedded data in Funda pages."""

    NUXT_DATA_PATTERN = re.compile(
        r'<script[^>]*id="__NUXT_DATA__"[^>]*>([^<]+)</script>', re.DOTALL
    )
    JSON_LD_PATTERN = re.compile(
        r'<script type="application/ld\+json"[^>]*>([^<]+)</script>'
    )

    def __init__(self, page_source: str):
        self.page_source = page_source
        self._nuxt_data: list[Any] | None = None
        self._listing_data: dict[str, Any] | None = None
        self._local_insights: dict[str, Any] | None = None
        self._json_ld: dict[str, Any] | None = None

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
        """Resolved cachedListingData_nl object with all listing info."""
        if self._listing_data is None and self.nuxt_data:
            resolver = NuxtResolver(self.nuxt_data)
            for item in self.nuxt_data:
                if isinstance(item, dict) and 'cachedListingData_nl' in item:
                    self._listing_data = resolver.resolve(item['cachedListingData_nl'])
                    # Also grab local insights while we're here
                    for key in item:
                        if key.startswith('localInsights-'):
                            self._local_insights = resolver.resolve(item[key])
                    break
        return self._listing_data

    @property
    def json_ld(self) -> dict[str, Any] | None:
        """JSON-LD structured data."""
        if self._json_ld is None:
            match = self.JSON_LD_PATTERN.search(self.page_source)
            if match:
                try:
                    self._json_ld = json.loads(match.group(1))
                except json.JSONDecodeError:
                    pass
        return self._json_ld

    def _get(self, *keys: str, default: Any = None) -> Any:
        """Safely get nested value from listing_data."""
        data = self.listing_data
        for key in keys:
            if not isinstance(data, dict):
                return default
            data = data.get(key)
            if data is None:
                return default
        return data

    # Simple property accessors - no more complex extraction logic
    def extract_global_id(self) -> int | None:
        return self._get('globalId')

    def extract_description(self) -> str | None:
        return self._get('description', 'content')

    def extract_price(self) -> int | None:
        return self._get('price', 'numericPrice')

    def extract_coordinates(self) -> Coordinates | None:
        coords = self._get('coordinates')
        if coords and 'lat' in coords and 'lng' in coords:
            lat, lng = coords['lat'], coords['lng']
            if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
                return Coordinates(lat=float(lat), lng=float(lng))
        return None

    def extract_media_ids(self) -> list[str]:
        """Get photo and floor plan IDs (excludes 360 photos)."""
        media_ids = []

        # Regular photos
        photos = self._get('media', 'photos', 'items') or []
        for photo in photos:
            if isinstance(photo, dict) and 'id' in photo:
                media_ids.append(photo['id'])

        # Floor plans
        floorplans = self._get('media', 'legacyFloorPlan', 'items') or []
        for fp in floorplans:
            if isinstance(fp, dict) and 'id' in fp:
                media_ids.append(fp['id'])

        return media_ids

    def extract_photos_360(self) -> list[Photo360]:
        """Get 360 photo info (stored separately, not downloadable as images)."""
        photos = []
        items = self._get('media', 'legacyPhotos360', 'items') or []
        for item in items:
            if isinstance(item, dict) and 'id' in item:
                photos.append(Photo360(
                    name=item.get('displayName'),
                    id=item['id']
                ))
        return photos

    def extract_video_urls(self) -> list[str]:
        base_url = self._get('media', 'videos', 'mediaBaseUrl') or ''
        items = self._get('media', 'videos', 'items') or []
        urls = []
        for item in items:
            if isinstance(item, dict) and 'id' in item:
                video_id = item['id']
                # Convert HLS URL to watchable URL
                watch_url = base_url.replace('{id}/manifest/video.m3u8', f'{video_id}/watch')
                urls.append(watch_url)
        return urls

    def extract_brochure_url(self) -> str | None:
        return self._get('media', 'brochureUrl')

    def extract_virtual_tour_url(self) -> str | None:
        return self._get('media', 'virtualTour')

    def extract_google_maps_url(self) -> str | None:
        return self._get('googleMapsObjectUrl')

    def extract_publication_date(self) -> str | None:
        return self._get('publicationDate')

    def extract_open_house_dates(self) -> list[str]:
        dates = self._get('promo', 'openHouseDates')
        if dates and isinstance(dates, list):
            return dates
        nvm_dates = self._get('promo', 'nvmOpenHouseDates')
        if nvm_dates and isinstance(nvm_dates, list):
            return nvm_dates
        return []

    def extract_characteristics(self) -> dict[str, Any]:
        """Extract kenmerken from features array."""
        kenmerken: dict[str, Any] = {}
        features = self._get('features') or []

        if not self.nuxt_data:
            return kenmerken

        resolver = NuxtResolver(self.nuxt_data)

        for feature in features:
            if not isinstance(feature, dict):
                continue
            items = feature.get('KenmerkenList', [])
            for item_ref in items:
                item = resolver.resolve(item_ref)
                if isinstance(item, dict) and 'Label' in item and 'Value' in item:
                    label = item['Label']
                    value = item['Value']
                    if isinstance(label, str) and value is not None:
                        kenmerken[label] = value
        return kenmerken

    def extract_broker_info(self) -> BrokerInfo | None:
        tracking = self._get('tracking')
        if tracking and 'broker_id' in tracking:
            return BrokerInfo(
                id=tracking.get('broker_id'),
                association=tracking.get('broker_association')
            )
        return None

    def extract_local_insights(self) -> LocalInsights | None:
        if self._local_insights:
            return LocalInsights(
                city=self._local_insights.get('city'),
                neighbourhood=self._local_insights.get('neighbourhood'),
                inhabitants=self._local_insights.get('inhabitants'),
                families_with_children=self._local_insights.get('familiesWithChildren'),
                average_asking_price_per_m2=self._local_insights.get('averageAskingPricePerM2'),
            )
        return None

    def extract_object_insights(self) -> ObjectInsights | None:
        insights = self._get('objectInsights')
        if insights:
            return ObjectInsights(
                views=insights.get('views'),
                saves=insights.get('saves')
            )
        return None

    # Address details
    def extract_postcode(self) -> str | None:
        return self._get('address', 'postcode')

    def extract_house_number(self) -> str | None:
        return self._get('address', 'houseNumber')

    def extract_province(self) -> str | None:
        return self._get('address', 'province')

    def extract_neighbourhood(self) -> str | None:
        return self._get('address', 'neighborhood', 'name')

    # Property details
    def extract_object_type(self) -> str | None:
        return self._get('objectType')

    def extract_status(self) -> str | None:
        return self._get('tracking', 'listing_status')

    def extract_price_formatted(self) -> str | None:
        return self._get('price', 'sellingPrice') or self._get('price', 'rentalPrice')

    # Fast view features (quick summary)
    def extract_energy_label(self) -> str | None:
        return self._get('featuresFastView', 'energyLabel')

    def extract_living_area(self) -> str | None:
        return self._get('featuresFastView', 'livingArea')

    def extract_plot_area(self) -> str | None:
        return self._get('featuresFastView', 'plotArea')

    def extract_bedrooms(self) -> str | None:
        return self._get('featuresFastView', 'numberOfBedrooms')


class URLParser:
    """Parser for Funda listing URLs."""

    LISTING_ID_PATTERN = re.compile(r"/(\d{7,8})/?(?:\?|$|#)")
    ADDRESS_PATTERN = re.compile(
        r"/(?:huis|appartement|woonhuis|villa|penthouse|studio|kamer)-([^/]+)/\d+"
    )

    @classmethod
    def extract_listing_id(cls, url: str) -> str | None:
        match = cls.LISTING_ID_PATTERN.search(url)
        return match.group(1) if match else None

    @classmethod
    def extract_address(cls, url: str) -> str | None:
        match = cls.ADDRESS_PATTERN.search(url)
        return match.group(1).replace("-", "_") if match else None

    @classmethod
    def extract_listing_type(cls, url: str) -> ListingType:
        if "/koop/" in url:
            return ListingType.KOOP
        elif "/huur/" in url:
            return ListingType.HUUR
        return ListingType.UNKNOWN


def parse_listing(url: str, page_source: str) -> ListingInfo:
    """Parse a Funda listing page and return structured listing information."""
    parser = NuxtDataParser(page_source)

    # Get listing ID from URL or page data
    listing_id = URLParser.extract_listing_id(url)
    if not listing_id:
        global_id = parser.extract_global_id()
        listing_id = str(global_id) if global_id else "unknown"

    listing_type = URLParser.extract_listing_type(url)

    # Get basic info from JSON-LD
    name = None
    street_address = None
    locality = None
    json_ld_price = None

    if parser.json_ld:
        name = parser.json_ld.get("name")
        address = parser.json_ld.get("address", {})
        street_address = address.get("streetAddress")
        locality = address.get("addressLocality")
        try:
            json_ld_price = int(parser.json_ld.get("offers", {}).get("price", 0)) or None
        except (ValueError, TypeError):
            pass

    return ListingInfo(
        url=url,
        listing_id=listing_id,
        listing_type=listing_type,
        name=name,
        street_address=street_address,
        locality=locality,
        price=json_ld_price or parser.extract_price(),
        price_formatted=parser.extract_price_formatted(),
        full_description=parser.extract_description(),
        # Address details
        postcode=parser.extract_postcode(),
        house_number=parser.extract_house_number(),
        province=parser.extract_province(),
        neighbourhood=parser.extract_neighbourhood(),
        # Property details
        object_type=parser.extract_object_type(),
        status=parser.extract_status(),
        energy_label=parser.extract_energy_label(),
        living_area=parser.extract_living_area(),
        plot_area=parser.extract_plot_area(),
        bedrooms=parser.extract_bedrooms(),
        # Structured data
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
