"""
Location Handler
When user shares location, show options for what to find nearby.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from utils.database import get_user, set_session
from services.places_service import find_nearby, get_maps_link


async def location_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Save the user's location and present nearby-place category buttons."""
    user_id = update.effective_user.id
    location = update.message.location
    lat, lng = location.latitude, location.longitude

    # Save location in session for follow-up queries
    set_session(user_id, last_intent="location", context={"lat": lat, "lng": lng})

    keyboard = [
        [
            InlineKeyboardButton("☕ Cafe", callback_data=f"nearby_cafe_{lat}_{lng}"),
            InlineKeyboardButton("🛒 Supermarket", callback_data=f"nearby_supermarket_{lat}_{lng}"),
        ],
        [
            InlineKeyboardButton("🏪 Convenience store", callback_data=f"nearby_convenience_{lat}_{lng}"),
            InlineKeyboardButton("💊 Pharmacy", callback_data=f"nearby_pharmacy_{lat}_{lng}"),
        ],
        [
            InlineKeyboardButton("🚇 Train station", callback_data=f"nearby_subway_{lat}_{lng}"),
            InlineKeyboardButton("💴 ATM", callback_data=f"nearby_atm_{lat}_{lng}"),
        ],
        [
            InlineKeyboardButton("🏥 Hospital / clinic", callback_data=f"nearby_hospital_{lat}_{lng}"),
            InlineKeyboardButton("🍽 Restaurant", callback_data=f"nearby_restaurant_{lat}_{lng}"),
        ],
    ]

    await update.message.reply_text(
        "📍 Got your location! What are you looking for?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def handle_nearby_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, data: str):
    """Handle the nearby_TYPE_lat_lng callback pattern."""
    query = update.callback_query
    await query.answer()

    # Parse: nearby_cafe_35.6762_139.6503
    parts = data.split("_")
    # parts = ['nearby', 'cafe', '35.6762', '139.6503']
    # handle multi-word types like 'convenience'
    place_type = parts[1]
    lat = float(parts[2])
    lng = float(parts[3])

    await query.edit_message_text("🔍 Searching nearby...")

    result = find_nearby(lat, lng, place_type)
    maps_link = get_maps_link(lat, lng, place_type)

    keyboard = [[
        InlineKeyboardButton("🗺 Open in Google Maps", url=maps_link),
        InlineKeyboardButton("🔄 Search again", callback_data=f"nearby_{place_type}_{lat}_{lng}")
    ]]

    await query.edit_message_text(
        result,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
