"""Data models for Funda listing information."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ListingType(Enum):
    """Type of property listing."""

    KOOP = "koop"  # For sale
    HUUR = "huur"  # For rent
    UNKNOWN = "unknown"


class MediaCategory(Enum):
    """Category of downloaded media file."""

    PHOTO = "photo"
    FLOORPLAN = "floorplan"
    DOCUMENT = "document"


@dataclass
class Coordinates:
    """Geographic coordinates of a property."""

    lat: float
    lng: float


@dataclass
class BrokerInfo:
    """Information about the listing broker."""

    id: str | None = None
    association: str | None = None


@dataclass
class LocalInsights:
    """Neighborhood statistics and insights."""

    city: str | None = None
    neighbourhood: str | None = None
    inhabitants: int | None = None
    families_with_children: float | None = None
    average_asking_price_per_m2: float | None = None


@dataclass
class ObjectInsights:
    """Listing engagement statistics."""

    views: int | None = None
    saves: int | None = None


@dataclass
class Photo360:
    """360-degree photo information."""

    name: str | None
    id: str


@dataclass
class ListingInfo:
    """Complete information about a Funda property listing."""

    url: str
    listing_id: str
    listing_type: ListingType

    # Basic info
    name: str | None = None
    street_address: str | None = None
    locality: str | None = None
    price: int | None = None
    price_formatted: str | None = None
    full_description: str | None = None

    # Address details
    postcode: str | None = None
    house_number: str | None = None
    province: str | None = None
    neighbourhood: str | None = None

    # Property details
    object_type: str | None = None
    status: str | None = None
    energy_label: str | None = None
    living_area: str | None = None
    plot_area: str | None = None
    bedrooms: str | None = None

    # Structured data
    characteristics: dict[str, Any] = field(default_factory=dict)
    coordinates: Coordinates | None = None
    broker: BrokerInfo | None = None
    local_insights: LocalInsights | None = None
    object_insights: ObjectInsights | None = None

    # Media
    media_ids: list[str] = field(default_factory=list)
    video_urls: list[str] = field(default_factory=list)
    photos_360: list[Photo360] = field(default_factory=list)
    brochure_url: str | None = None
    virtual_tour_url: str | None = None
    google_maps_url: str | None = None

    # Dates
    publication_date: str | None = None
    open_house_dates: list[str] = field(default_factory=list)

    # Raw data
    json_ld: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert listing info to a dictionary for JSON serialization."""
        result: dict[str, Any] = {
            "url": self.url,
            "listing_id": self.listing_id,
            "listing_type": self.listing_type.value,
        }

        if self.name:
            result["name"] = self.name
        if self.street_address:
            result["street_address"] = self.street_address
        if self.locality:
            result["locality"] = self.locality
        if self.price:
            result["price"] = self.price
        if self.price_formatted:
            result["price_formatted"] = self.price_formatted

        # Address details
        if self.postcode:
            result["postcode"] = self.postcode
        if self.house_number:
            result["house_number"] = self.house_number
        if self.province:
            result["province"] = self.province
        if self.neighbourhood:
            result["neighbourhood"] = self.neighbourhood

        # Property details
        if self.object_type:
            result["object_type"] = self.object_type
        if self.status:
            result["status"] = self.status
        if self.energy_label:
            result["energy_label"] = self.energy_label
        if self.living_area:
            result["living_area"] = self.living_area
        if self.plot_area:
            result["plot_area"] = self.plot_area
        if self.bedrooms:
            result["bedrooms"] = self.bedrooms

        if self.characteristics:
            result["kenmerken"] = self.characteristics

        if self.coordinates:
            result["coordinates"] = {"lat": self.coordinates.lat, "lng": self.coordinates.lng}

        if self.broker:
            result["broker"] = {"id": self.broker.id, "association": self.broker.association}

        if self.local_insights:
            result["local_insights"] = {
                "city": self.local_insights.city,
                "neighbourhood": self.local_insights.neighbourhood,
                "inhabitants": self.local_insights.inhabitants,
                "families_with_children": self.local_insights.families_with_children,
                "average_asking_price_per_m2": self.local_insights.average_asking_price_per_m2,
            }

        if self.object_insights:
            result["insights"] = {
                "views": self.object_insights.views,
                "saves": self.object_insights.saves,
            }

        if self.video_urls:
            result["video_urls"] = self.video_urls
        if self.photos_360:
            result["photos_360"] = [{"name": p.name, "id": p.id} for p in self.photos_360]
        if self.brochure_url:
            result["brochure_url"] = self.brochure_url
        if self.virtual_tour_url:
            result["virtual_tour_url"] = self.virtual_tour_url
        if self.google_maps_url:
            result["google_maps_url"] = self.google_maps_url

        if self.publication_date:
            result["publication_date"] = self.publication_date
        if self.open_house_dates:
            result["open_house_dates"] = self.open_house_dates

        if self.json_ld:
            result["json_ld"] = self.json_ld

        return result


@dataclass
class DownloadedFile:
    """Information about a downloaded file."""

    filepath: str
    media_id: str
    category: MediaCategory
    size_bytes: int


@dataclass
class DownloadStats:
    """Statistics about downloaded files by category."""

    photos: int = 0
    floorplans: int = 0
    documents: int = 0

    @property
    def total(self) -> int:
        """Total number of downloaded files."""
        return self.photos + self.floorplans + self.documents


@dataclass
class DownloadResult:
    """Result of a download operation."""

    output_dir: str
    downloaded_files: list[DownloadedFile] = field(default_factory=list)
    failed_ids: list[str] = field(default_factory=list)
    stats: DownloadStats = field(default_factory=DownloadStats)

    @property
    def success_count(self) -> int:
        """Number of successfully downloaded files."""
        return len(self.downloaded_files)

    @property
    def failure_count(self) -> int:
        """Number of failed downloads."""
        return len(self.failed_ids)
