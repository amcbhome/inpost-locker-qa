import math
from urllib.parse import quote

import pandas as pd
import requests

POSTCODES_API = "https://api.postcodes.io/postcodes/"


def haversine_miles(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in miles."""
    radius_miles = 3958.7613
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * radius_miles * math.asin(math.sqrt(a))


def nearby_lockers(frame, latitude, longitude, radius_miles=5):
    """Return lockers with valid coordinates, sorted by straight-line distance."""
    result = frame.copy()
    result["Latitude"] = pd.to_numeric(result["Latitude"], errors="coerce")
    result["Longitude"] = pd.to_numeric(result["Longitude"], errors="coerce")
    result = result.dropna(subset=["Latitude", "Longitude"]).copy()
    if result.empty:
        return result
    result["Distance_Miles"] = result.apply(
        lambda row: haversine_miles(
            float(latitude), float(longitude),
            float(row["Latitude"]), float(row["Longitude"])
        ),
        axis=1,
    )
    return result[result["Distance_Miles"] <= float(radius_miles)].sort_values(
        "Distance_Miles"
    ).reset_index(drop=True)


def geocode_postcode(postcode):
    """Resolve a UK postcode to coordinates using postcodes.io."""
    cleaned = quote(" ".join(str(postcode).strip().split()))
    if not cleaned:
        raise ValueError("Enter a UK postcode.")
    response = requests.get(POSTCODES_API + cleaned, timeout=12)
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != 200 or not payload.get("result"):
        raise ValueError("I couldn't find that postcode. Please check it and try again.")
    result = payload["result"]
    return float(result["latitude"]), float(result["longitude"]), result.get("postcode", postcode)


def google_maps_directions_url(origin_lat, origin_lon, destination_lat, destination_lon, mode):
    """Build a Google Maps directions URL; Google calculates the route."""
    return (
        "https://www.google.com/maps/dir/?api=1"
        f"&origin={origin_lat},{origin_lon}"
        f"&destination={destination_lat},{destination_lon}"
        f"&travelmode={mode}"
    )
