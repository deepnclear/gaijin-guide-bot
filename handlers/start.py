"""
Start and Settings Handlers
Onboarding and user preference management.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from utils.database import get_user, update_user

WELCOME_MESSAGE = """👋 **Gaijin Guide**
_Your pocket companion for navigating {country}_

Not fluent? No problem. I've got you.

**Point your camera at:**
📸 A menu → every dish translated, described, priced in your currency
🏷 A supermarket label → what it is, what's in it, fair price or not
🧾 A receipt → line-by-line breakdown, suspicious charges flagged
🎫 A ticket machine → step-by-step, which buttons to press
🪧 Any sign → instant translation with context

**Or just ask:**
🚇 "How do I buy a Suica card?"
🗣 "How do I ask for no shellfish in Japanese?"
🏥 "Where's the nearest pharmacy?"
🆘 "I lost my wallet — what do I do?"

📍 Share your location to find cafes, konbini, pharmacies, ATMs and more nearby.

Type /settings to set your home currency and dietary restrictions.
"""


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send the welcome message and create a user record on first visit."""
    user_id = update.effective_user.id
    username = update.effective_user.first_name or "traveller"
    user = get_user(user_id)

    # Save username if we have it
    update_user(user_id, username=username)

    country = user.get("country", "Japan")
    await update.message.reply_text(
        WELCOME_MESSAGE.format(country=country),
        parse_mode="Markdown"
    )


async def settings_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Display the user's current settings with buttons to change each field."""
    user_id = update.effective_user.id
    user = get_user(user_id)

    currency = user.get("home_currency", "USD")
    country = user.get("country", "Japan")
    dietary = user.get("dietary", [])
    dietary_str = ", ".join(dietary) if dietary else "None set"

    text = (
        f"⚙️ **Gaijin Guide — Your Settings**\n\n"
        f"🌍 Country: {country}\n"
        f"💰 Home currency: {currency}\n"
        f"🥗 Dietary restrictions: {dietary_str}\n\n"
        "Tap a button to change:"
    )

    keyboard = [
        [
            InlineKeyboardButton("🌍 Change country", callback_data="set_country"),
            InlineKeyboardButton("💰 Change currency", callback_data="set_currency"),
        ],
        [
            InlineKeyboardButton("🥗 Set dietary needs", callback_data="set_dietary"),
        ]
    ]

    await update.message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
