"""
Google Places Service
Finds nearby cafes, supermarkets, pharmacies, convenience stores etc.
Falls back to a helpful message if no API key is configured.
"""

import httpx
from config import GOOGLE_PLACES_API_KEY

PLACES_URL = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"

PLACE_TYPE_MAP = {
    "cafe": ("cafe", "☕"),
    "coffee": ("cafe", "☕"),
    "supermarket": ("supermarket", "🛒"),
    "grocery": ("supermarket", "🛒"),
    "pharmacy": ("pharmacy", "💊"),
    "drugstore": ("pharmacy", "💊"),
    "convenience": ("convenience_store", "🏪"),
    "konbini": ("convenience_store", "🏪"),
    "7eleven": ("convenience_store", "🏪"),
    "hospital": ("hospital", "🏥"),
    "atm": ("atm", "💴"),
    "restaurant": ("restaurant", "🍽"),
    "food": ("restaurant", "🍽"),
    "subway": ("subway_station", "🚇"),
    "station": ("train_station", "🚉"),
}


def find_nearby(lat: float, lng: float, query: str, radius: int = 800) -> str:
    """Find nearby places and return a formatted string response."""

    if not GOOGLE_PLACES_API_KEY:
        return (
            "📍 Location received!\n\n"
            "To find nearby places, add your Google Places API key to the .env file.\n"
            "Get one free at: console.cloud.google.com\n\n"
            "In the meantime, in Japan:\n"
            "• 7-Eleven, FamilyMart, Lawson are everywhere (konbini)\n"
            "• Look for the ¥ sign or drug store signs for pharmacies\n"
            "• Most train stations have cafes nearby"
        )

    # Determine place type from query
    place_type = "establishment"
    emoji = "📍"
    query_lower = query.lower()
    for keyword, (ptype, pemoji) in PLACE_TYPE_MAP.items():
        if keyword in query_lower:
            place_type = ptype
            emoji = pemoji
            break

    params = {
        "location": f"{lat},{lng}",
        "radius": radius,
        "type": place_type,
        "key": GOOGLE_PLACES_API_KEY,
        "language": "en"
    }

    try:
        resp = httpx.get(PLACES_URL, params=params, timeout=8)
        data = resp.json()

        if data.get("status") != "OK" or not data.get("results"):
            return f"No {place_type.replace('_', ' ')}s found within {radius}m. Try moving to a busier area."

        results = data["results"][:5]
        lines = [f"{emoji} **Nearby {place_type.replace('_', ' ')}s:**\n"]

        for i, place in enumerate(results, 1):
            name = place.get("name", "Unknown")
            address = place.get("vicinity", "")
            rating = place.get("rating", "")
            open_now = place.get("opening_hours", {}).get("open_now")

            status = "🟢 Open" if open_now is True else "🔴 Closed" if open_now is False else ""
            rating_str = f"⭐ {rating}" if rating else ""

            lines.append(f"{i}. **{name}**")
            if address:
                lines.append(f"   📍 {address}")
            if rating_str or status:
                lines.append(f"   {rating_str}  {status}".strip())
            lines.append("")

        lines.append("💡 Tip: Show your phone map to anyone if you're lost — most people will help point the way.")
        return "\n".join(lines)

    except Exception as e:
        return f"Couldn't fetch nearby places right now. Try Google Maps — search for: {place_type} near me"


def get_maps_link(lat: float, lng: float, place_type: str) -> str:
    """Generate a Google Maps search link."""
    query = place_type.replace("_", "+")
    return f"https://www.google.com/maps/search/{query}/@{lat},{lng},16z"
