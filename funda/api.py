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


LISTING_API_URL = "https://listing-detail-page.funda.io/api/v4/listing/object/{global_id}"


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
