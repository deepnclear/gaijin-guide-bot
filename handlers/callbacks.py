"""
Callback Handler
Handles all InlineKeyboardButton presses.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from utils.database import get_user, set_session


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Route all InlineKeyboardButton presses to the appropriate handler."""
    query = update.callback_query
    data = query.data
    user_id = query.from_user.id

    # Route to the right handler based on prefix
    if data.startswith("nearby_"):
        from handlers.location import handle_nearby_callback
        await handle_nearby_callback(update, context, data)

    elif data == "set_country":
        await query.answer()
        set_session(user_id, last_intent="settings", context={"awaiting_input": "country"})
        await query.edit_message_text(
            "🌍 Which country are you in? (e.g. Japan, South Korea, Thailand)"
        )

    elif data == "set_currency":
        await query.answer()
        set_session(user_id, last_intent="settings", context={"awaiting_input": "currency"})
        keyboard = [
            [
                InlineKeyboardButton("🇺🇸 USD", callback_data="currency_USD"),
                InlineKeyboardButton("🇪🇺 EUR", callback_data="currency_EUR"),
                InlineKeyboardButton("🇬🇧 GBP", callback_data="currency_GBP"),
            ],
            [
                InlineKeyboardButton("🇦🇺 AUD", callback_data="currency_AUD"),
                InlineKeyboardButton("🇨🇦 CAD", callback_data="currency_CAD"),
                InlineKeyboardButton("🇨🇭 CHF", callback_data="currency_CHF"),
            ],
            [
                InlineKeyboardButton("✏️ Other (type it)", callback_data="currency_other"),
            ]
        ]
        await query.edit_message_text(
            "💰 What's your home currency?",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data.startswith("currency_"):
        currency_code = data.replace("currency_", "")
        if currency_code == "other":
            await query.answer()
            set_session(user_id, last_intent="settings", context={"awaiting_input": "currency"})
            await query.edit_message_text("💰 Type your currency code (e.g. SGD, BRL, INR):")
        else:
            from utils.database import update_user
            update_user(user_id, home_currency=currency_code)
            set_session(user_id, last_intent="settings", context={})
            await query.answer(f"✅ Currency set to {currency_code}")
            await query.edit_message_text(f"✅ Home currency set to **{currency_code}**", parse_mode="Markdown")

    elif data == "set_dietary":
        await query.answer()
        keyboard = [
            [
                InlineKeyboardButton("🥦 Vegetarian", callback_data="diet_vegetarian"),
                InlineKeyboardButton("🌱 Vegan", callback_data="diet_vegan"),
            ],
            [
                InlineKeyboardButton("🌾 Gluten-free", callback_data="diet_gluten-free"),
                InlineKeyboardButton("🥛 Dairy-free", callback_data="diet_dairy-free"),
            ],
            [
                InlineKeyboardButton("🥜 Nut allergy", callback_data="diet_nut allergy"),
                InlineKeyboardButton("🦐 No shellfish", callback_data="diet_no shellfish"),
            ],
            [
                InlineKeyboardButton("🐷 Halal", callback_data="diet_halal"),
                InlineKeyboardButton("✡️ Kosher", callback_data="diet_kosher"),
            ],
            [
                InlineKeyboardButton("✏️ Type custom", callback_data="diet_custom"),
                InlineKeyboardButton("🗑 Clear all", callback_data="diet_clear"),
            ],
        ]
        await query.edit_message_text(
            "🥗 Select your dietary restrictions (tap all that apply, then type /settings to see your profile):",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data.startswith("diet_"):
        restriction = data.replace("diet_", "")
        user = get_user(user_id)
        current = user.get("dietary", [])

        if restriction == "clear":
            from utils.database import update_user
            update_user(user_id, dietary=[])
            await query.answer("Cleared")
            await query.edit_message_text("🗑 Dietary restrictions cleared.")

        elif restriction == "custom":
            set_session(user_id, last_intent="settings", context={"awaiting_input": "dietary"})
            await query.answer()
            await query.edit_message_text(
                "✏️ Type your dietary restrictions, separated by commas:\n"
                "e.g. _vegetarian, no pork, tree nut allergy_",
                parse_mode="Markdown"
            )
        else:
            from utils.database import update_user
            if restriction not in current:
                current.append(restriction)
                update_user(user_id, dietary=current)
                await query.answer(f"✅ Added: {restriction}")
            else:
                current.remove(restriction)
                update_user(user_id, dietary=current)
                await query.answer(f"Removed: {restriction}")
            await query.edit_message_text(
                f"🥗 Current restrictions: {', '.join(current) if current else 'None'}\n\n"
                "Keep tapping to toggle, or /settings to review.",
                reply_markup=query.message.reply_markup
            )

    elif data.startswith("phrases_"):
        await query.answer()
        situation_map = {
            "phrases_ordering": "ordering food at a restaurant in Japan",
            "phrases_transit": "buying tickets and navigating train stations in Japan",
            "phrases_shopping": "shopping at a supermarket or store in Japan",
            "phrases_medical": "visiting a pharmacy or clinic in Japan",
            "phrases_emergency": "getting emergency help in Japan",
        }
        situation = situation_map.get(data, data.replace("phrases_", "").replace("_", " "))
        user = get_user(user_id)

        from services.ai_service import get_phrases_for_situation
        await context.bot.send_chat_action(
            chat_id=query.message.chat_id, action="typing"
        )
        response = get_phrases_for_situation(situation, user.get("country", "Japan"))
        await query.message.reply_text(response, parse_mode="Markdown")

    elif data == "ticket_help":
        await query.answer()
        await query.message.reply_text(
            "🎫 *Buying a subway ticket in Japan — step by step:*\n\n"
            "1. Find the fare map above the machines (shows prices per station)\n"
            "2. Check your destination's price — if unsure, buy the minimum (¥170-200)\n"
            "3. Press the English button (英語) if available — top right on most machines\n"
            "4. Select your fare amount on the touchscreen\n"
            "5. Insert cash (machines take coins and ¥1000 notes, some take ¥5000/¥10000)\n"
            "6. Take your ticket AND your change\n\n"
            "💡 *Pro tip:* Get a Suica or Pasmo IC card at any major station — "
            "tap in/out everywhere, no need to calculate fares. Top up with cash at any machine.",
            parse_mode="Markdown"
        )

    elif data == "plan_route":
        await query.answer()
        set_session(user_id, last_intent="transit", context={"awaiting_input": "route"})
        await query.message.reply_text(
            "🗺 Where do you want to go? Tell me:\n"
            "• Where you are now (or your station)\n"
            "• Where you want to go\n\n"
            "e.g. *Shinjuku to Asakusa* or *I'm at Tokyo Station, want to get to Shibuya*",
            parse_mode="Markdown"
        )

    elif data.startswith("panic_"):
        await query.answer()
        from handlers.text import INSTANT_RELIEF, _get_emergency_response
        panic_map = {
            "panic_station": "station_lost",
            "panic_card":    "card_declined",
            "panic_trash":   "trash_frustration",
            "panic_train":   "missed_last_train",
        }
        if data == "panic_emergency":
            user = get_user(user_id)
            response = _get_emergency_response("", user.get("country", "Japan"))
            await query.message.reply_text(response, parse_mode="Markdown")
        elif data in panic_map:
            response = INSTANT_RELIEF.get(panic_map[data], "Tell me more — what's happening?")
            await query.message.reply_text(response)

    else:
        await query.answer("Coming soon!")
