"""API client for Funda mobile API."""

from typing import Any

from funda.models import (
    BrokerInfo,
    Coordinates,
    ListingInfo,
    ListingType,
    ObjectInsights,
    Photo360,
)


# Mobile API endpoints (no bot detection, works with simple requests)
LISTING_API_URL = "https://listing-detail-page.funda.io/api/v4/listing/object/nl/{global_id}"
LISTING_API_URL_BY_TINYID = "https://listing-detail-page.funda.io/api/v4/listing/object/nl/tinyId/{tiny_id}"
SEARCH_API_URL = "https://listing-search-wonen.funda.io/_msearch/template"
LISTING_SUMMARY_URL = "https://listing-detail-summary.funda.io/api/v1/listing/nl/{global_id}"

# Headers required for mobile API access
SEARCH_HEADERS = {
    "user-agent": "Dart/3.9 (dart:io)",
    "content-type": "application/x-ndjson",
    "referer": "https://www.funda.nl/",
}


def build_search_query(
    offering_type: str = "buy",
    availability: list[str] | None = None,
    property_type: list[str] | None = None,
    zoning: list[str] | None = None,
    page: int = 0,
    page_size: int = 15,
    sort_field: str | None = None,
    sort_order: str | None = None,
    location_ids: list[str] | None = None,
    price_min: int | None = None,
    price_max: int | None = None,
    floor_area_min: int | None = None,
    floor_area_max: int | None = None,
) -> str:
    """Build an Elasticsearch NDJSON search query for Funda listings.

    Args:
        offering_type: "buy" or "rent"
        availability: List of availability statuses, default ["available", "negotiations"]
        property_type: List like ["single"] for single homes
        zoning: List like ["residential"]
        page: Page number (0-indexed)
        page_size: Results per page
        sort_field: Sort by field (e.g., "price", "publication_date")
        sort_order: "asc" or "desc"
        location_ids: List of location identifiers (e.g., ["amsterdam", "gemeente-amsterdam"])
        price_min: Minimum price
        price_max: Maximum price
        floor_area_min: Minimum floor area in m²
        floor_area_max: Maximum floor area in m²

    Returns:
        NDJSON formatted string for the search API
    """
    if availability is None:
        availability = ["available", "negotiations"]
    if property_type is None:
        property_type = ["single"]
    if zoning is None:
        zoning = ["residential"]

    params: dict[str, Any] = {
        "availability": availability,
        "type": property_type,
        "zoning": zoning,
        "publication_date": {"no_preference": True},
        "offering_type": offering_type,
        "page": {"from": page * page_size, "size": page_size},
        "sort": {"field": sort_field, "order": sort_order},
    }

    # Add location filter if specified
    if location_ids:
        params["locations"] = location_ids

    # Add price range if specified
    if price_min is not None or price_max is not None:
        params["price"] = {}
        if price_min is not None:
            params["price"]["min"] = price_min
        if price_max is not None:
            params["price"]["max"] = price_max

    # Add floor area range if specified
    if floor_area_min is not None or floor_area_max is not None:
        params["floor_area"] = {}
        if floor_area_min is not None:
            params["floor_area"]["min"] = floor_area_min
        if floor_area_max is not None:
            params["floor_area"]["max"] = floor_area_max

    import json
    index_line = json.dumps({"index": "listings-wonen-searcher-alias-prod"})
    query_line = json.dumps({"id": "search_result_20250805", "params": params})

    return f"{index_line}\n{query_line}\n"


def parse_search_response(response_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse the search API response and return a list of listing summaries.

    Returns a list of dicts with keys: global_id, address, price, floor_area,
    bedrooms, energy_label, object_type, thumbnail_id, etc.
    """
    results = []
    responses = response_data.get("responses", [])

    if not responses:
        return results

    hits = responses[0].get("hits", {}).get("hits", [])

    for hit in hits:
        source = hit.get("_source", {})
        address = source.get("address", {})

        # Extract price - it's nested in a complex structure
        price_data = source.get("price", {})
        if isinstance(price_data, dict):
            selling_price = price_data.get("selling_price", [None])[0]
            rental_price = price_data.get("rental_price", [None])[0] if price_data.get("rental_price") else None
            price = selling_price or rental_price
        else:
            price = price_data

        results.append({
            "global_id": int(hit.get("_id", 0)),
            "address": {
                "street": address.get("street_name"),
                "house_number": address.get("house_number"),
                "postal_code": address.get("postal_code"),
                "city": address.get("city"),
                "province": address.get("province"),
                "neighbourhood": address.get("neighbourhood"),
            },
            "price": price,
            "floor_area": source.get("floor_area", [None])[0] if source.get("floor_area") else None,
            "plot_area": source.get("plot_area_range", {}).get("gte"),
            "bedrooms": source.get("number_of_bedrooms"),
            "energy_label": source.get("energy_label"),
            "object_type": source.get("object_type"),
            "construction_type": source.get("construction_type"),
            "thumbnail_ids": source.get("thumbnail_id", [])[:5],  # First 5 images
            "blikvanger": source.get("blikvanger", {}).get("text"),
            "publication_date": source.get("publish_date_utc"),
        })

    return results


def get_search_total(response_data: dict[str, Any]) -> int:
    """Get the total number of results from a search response."""
    responses = response_data.get("responses", [])
    if not responses:
        return 0
    return responses[0].get("hits", {}).get("total", {}).get("value", 0)


def parse_api_response(url: str, data: dict[str, Any]) -> ListingInfo:
    """Parse the mobile API response into a ListingInfo object."""
    identifiers = data.get("Identifiers", {})
    price_data = data.get("Price", {})
    address = data.get("AddressDetails", {})
    coords = data.get("Coordinates", {})
    media = data.get("Media", {})
    fast_view = data.get("FastView", {})
    tracking = data.get("Tracking", {})
    description = data.get("ListingDescription", {})

    # Determine listing type from URL or offering type
    offering_type = data.get("OfferingType", "")
    if "/koop/" in url or offering_type == "Sale":
        listing_type = ListingType.KOOP
    elif "/huur/" in url or offering_type == "Rent":
        listing_type = ListingType.HUUR
    else:
        listing_type = ListingType.UNKNOWN

    # Extract coordinates (API uses Latitude/Longitude)
    coordinates = None
    if coords.get("Latitude") and coords.get("Longitude"):
        coordinates = Coordinates(lat=float(coords["Latitude"]), lng=float(coords["Longitude"]))

    # Extract media IDs
    media_ids = []
    photos = media.get("Photos", {}).get("Items", [])
    for photo in photos:
        if isinstance(photo, dict) and "Id" in photo:
            media_ids.append(photo["Id"])

    floorplans = media.get("LegacyFloorPlan", {}).get("Items", [])
    for fp in floorplans:
        if isinstance(fp, dict) and "Id" in fp:
            media_ids.append(fp["Id"])

    # Extract 360 photos
    photos_360 = []
    items_360 = media.get("LegacyPhotos360", {}).get("Items", [])
    for item in items_360:
        if isinstance(item, dict) and "Id" in item:
            photos_360.append(Photo360(name=item.get("DisplayName"), id=item["Id"]))

    # Extract video URLs
    video_urls = []
    videos = media.get("Videos", {})
    video_base = videos.get("MediaBaseUrl", "")
    video_items = videos.get("Items", [])
    for item in video_items:
        if isinstance(item, dict) and "Id" in item:
            watch_url = video_base.replace("{id}/manifest/video.m3u8", f"{item['Id']}/watch")
            video_urls.append(watch_url)

    # Extract characteristics from KenmerkSections
    characteristics: dict[str, Any] = {}
    for section in data.get("KenmerkSections", []):
        if not isinstance(section, dict):
            continue
        for item in section.get("KenmerkenList", []):
            if isinstance(item, dict) and "Label" in item and "Value" in item:
                characteristics[item["Label"]] = item["Value"]

    # Extract broker info from tracking
    broker = None
    tracking_values = tracking.get("Values", {})
    broker_list = tracking_values.get("brokers", [])
    if broker_list and isinstance(broker_list[0], dict):
        broker = BrokerInfo(
            id=str(broker_list[0].get("broker_id")),
            association=broker_list[0].get("broker_association"),
        )

    # Extract object insights
    insights = data.get("ObjectInsights", {})
    object_insights = None
    if insights:
        object_insights = ObjectInsights(
            views=insights.get("Views"),
            saves=insights.get("Saves"),
        )

    return ListingInfo(
        url=url,
        listing_id=str(identifiers.get("TinyId", "")),
        listing_type=listing_type,
        name=address.get("Title"),
        street_address=address.get("Title"),
        locality=address.get("City") or address.get("SubTitle", "").split()[-1] if address.get("SubTitle") else None,
        price=price_data.get("NumericSellingPrice") or price_data.get("NumericRentalPrice"),
        price_formatted=price_data.get("SellingPrice") or price_data.get("RentalPrice"),
        full_description=description.get("Description"),
        # Address details (API uses PostCode with capital C)
        postcode=address.get("PostCode"),
        house_number=address.get("HouseNumber"),
        province=address.get("Province"),
        neighbourhood=address.get("NeighborhoodName"),
        # Property details
        object_type=data.get("ObjectType"),
        construction_type=data.get("ConstructionType"),
        status="verkocht" if data.get("IsSoldOrRented") else "beschikbaar",
        highlight_text=data.get("Promo", {}).get("Blikvanger", {}).get("Text"),
        energy_label=fast_view.get("EnergyLabel"),
        living_area=fast_view.get("LivingArea"),
        plot_area=fast_view.get("PlotArea"),
        bedrooms=fast_view.get("NumberOfBedrooms"),
        # Structured data
        characteristics=characteristics,
        coordinates=coordinates,
        broker=broker,
        object_insights=object_insights,
        media_ids=media_ids,
        video_urls=video_urls,
        photos_360=photos_360,
        brochure_url=data.get("Urls", {}).get("BrochureUrl"),
        google_maps_url=data.get("GoogleMapsObjectUrl"),
        publication_date=data.get("PublicationDate"),
    )
