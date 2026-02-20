"""
Text Message Handler
Routes text messages to the right service based on intent detection.
"""

from __future__ import annotations
import logging
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from utils.database import get_user, get_session, set_session
from services.ai_service import answer_text_question, get_phrases_for_situation, explain_transit

logger = logging.getLogger(__name__)

# Simple keyword-based pre-routing (saves an LLM call for obvious cases)
TRANSIT_KEYWORDS = [
    "ticket", "subway", "metro", "train", "bus", "station", "route",
    "how do i get", "how to get", "directions", "fare", "ic card",
    "suica", "pasmo", "transfer", "exit", "platform", "shinkansen",
    "jr pass", "last train", "which train", "how to get to",
    "how do i go", "how do i reach", "timetable", "schedule",
]

PHRASE_KEYWORDS = [
    "how do i say", "how to say", "phrase", "japanese for", "translate",
    "ask for", "say in", "speak", "language", "in japanese", "in korean",
    "in thai", "word for",
]

# Emergency only triggers on unambiguous distress phrases.
# "lost", "help", "sick" alone are too broad — navigation and general questions use them constantly.
EMERGENCY_KEYWORDS = [
    "i lost my", "stolen", "someone stole", "call police",
    "need ambulance", "lost my passport", "lost my wallet",
    "lost my phone", "medical emergency", "i'm in danger",
]

STRESS_SIGNALS = {
    "station_lost": [
        "can't find exit", "lost at", "stuck in station",
        "been looking for exit", "which exit", "can't find the exit",
        "lost in the station", "where is exit",
    ],
    "card_declined": [
        "card declined", "card won't work",
        "stuck at gate", "won't let me through", "gate won't open",
        "card not working",
    ],
    "trash_frustration": [
        "where are trash", "throw away", "dispose of",
        "garbage", "carrying trash", "no trash cans",
        "can't find trash", "trash bin",
        "banana peel", "wrapper", "what should i do with",
        "need to throw", "where do i put", "how do i get rid",
        "where can i throw", "where can i put",
    ],
    "missed_last_train": [
        "missed last train", "trains stopped", "no more trains",
        "km from hotel", "stranded", "how do i get back",
    ],
}

# Urgency context injected into the system prompt when a stress signal is detected.
# The AI uses this to prioritise reassurance and an immediate practical path.
_URGENCY_CONTEXTS = {
    "station_lost": (
        "The user is disoriented inside a station and may be anxious. "
        "Be calm and give one clear navigation action immediately."
    ),
    "card_declined": (
        "The user's card was declined at a gate and may be physically stuck. "
        "Give quick, practical troubleshooting — they need to act right now."
    ),
    "trash_frustration": (
        "The user is carrying rubbish and can't find a bin. "
        "Give them a direct, practical solution without making them feel bad about it."
    ),
    "missed_last_train": (
        "The user missed the last train and needs somewhere to stay until morning. "
        "Be reassuring — this is solvable and pretty common. Lead with the best option."
    ),
}

SITUATION_PATTERNS = {
    "ordering food": ["order", "food", "restaurant", "eat", "drink", "menu", "vegetarian", "vegan", "allergy"],
    "buying tickets": ["ticket", "machine", "station", "fare", "buy"],
    "shopping": ["buy", "shop", "purchase", "supermarket", "store", "pay"],
    "getting around": ["direction", "find", "where is", "how to get", "navigate"],
    "medical help": ["sick", "doctor", "pharmacy", "medicine", "hurt", "pain"],
}


def _detect_simple_intent(text: str) -> str:
    """Quick keyword check before sending to Claude.
    Transit is checked before emergency — 'I'm lost at the station' is navigation, not a crisis.
    """
    text_lower = text.lower()

    if any(kw in text_lower for kw in TRANSIT_KEYWORDS):
        return "transit"
    if any(kw in text_lower for kw in PHRASE_KEYWORDS):
        return "phrases"
    if any(kw in text_lower for kw in EMERGENCY_KEYWORDS):
        return "emergency"
    return "general"


def _detect_stress_signal(text: str) -> str | None:
    """Return a stress-signal key if the message matches a known frustration pattern, else None."""
    text_lower = text.lower()
    for signal_type, keywords in STRESS_SIGNALS.items():
        if any(kw in text_lower for kw in keywords):
            return signal_type
    return None


def _detect_situation(text: str):
    """Detect if user is asking for phrases for a specific situation."""
    text_lower = text.lower()
    for situation, keywords in SITUATION_PATTERNS.items():
        if any(kw in text_lower for kw in keywords):
            return situation
    return None


GREETING_KEYWORDS = {
    "hi", "hello", "hey", "good morning", "good afternoon",
    "good evening", "hey there", "hi there", "sup", "yo",
    "greetings", "hiya", "howdy",
}

THANKS_KEYWORDS = {"thanks", "thank you", "thx", "ty"}

ACKNOWLEDGMENT_KEYWORDS = {
    "ok", "okay", "got it", "cool", "nice", "awesome", "perfect", "great",
    "k", "kk", "alright", "sounds good", "roger", "understood", "👍",
}


async def text_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Route incoming text to the appropriate service based on intent detection."""
    user_id = update.effective_user.id
    message = update.message.text
    user = get_user(user_id)
    session = get_session(user_id)

    # Greetings and acknowledgments: respond immediately, no AI call needed
    msg_lower = message.lower().strip()
    if msg_lower in THANKS_KEYWORDS:
        await update.message.reply_text("You're welcome! 👍")
        return
    if msg_lower in ACKNOWLEDGMENT_KEYWORDS:
        await update.message.reply_text("👍")
        return
    if msg_lower in GREETING_KEYWORDS:
        await update.message.reply_text("Hey! How can I help you today in Japan?")
        return

    # Check if user is in a settings flow (handled in callbacks)
    if session.get("context", {}).get("awaiting_input"):
        await _handle_settings_input(update, context, message, user_id, session)
        return

    # Stress signals bypass intent routing — they always get a conversational AI
    # response with urgency context, never the mechanical transit/phrase handlers.
    stress_signal = _detect_stress_signal(message)
    urgency = _URGENCY_CONTEXTS.get(stress_signal, "") if stress_signal else ""
    intent = "general" if stress_signal else _detect_simple_intent(message)

    # Show typing indicator
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action="typing"
    )

    try:
        if intent == "emergency":
            response = _get_emergency_response(message, user.get("country", "Japan"))
            await update.message.reply_text(response, parse_mode="Markdown")

        elif intent == "phrases":
            situation = _detect_situation(message) or message
            response = get_phrases_for_situation(situation, user.get("country", "Japan"))
            await update.message.reply_text(response, parse_mode="Markdown")

        elif intent == "transit":
            response = explain_transit(
                message,
                user.get("country", "Japan"),
                user.get("home_currency", "USD")
            )
            keyboard = [[
                InlineKeyboardButton("🗣 Useful station phrases", callback_data="phrases_transit"),
                InlineKeyboardButton("🎫 Ticket machine help", callback_data="ticket_help"),
            ]]
            await update.message.reply_text(
                response,
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )

        else:
            response = answer_text_question(message, user, session, urgency)
            await update.message.reply_text(response, parse_mode="Markdown")

            # Save this exchange to conversation history
            history = session.get("context", {}).get("conversation_history", [])
            history = (history + [
                {"role": "user", "content": message},
                {"role": "assistant", "content": response},
            ])[-10:]
            set_session(user_id, last_intent="general", context={"conversation_history": history})
            return

        set_session(user_id, last_intent=intent)

    except Exception:
        logger.exception("Text handler failed for user %s", user_id)
        await update.message.reply_text(
            "I had trouble with that — could you rephrase? "
            "Or try: 'phrases for ordering food', 'how to buy a subway ticket', or just send me a photo."
        )


async def _handle_settings_input(update, context, message, user_id, session):
    """Handle free-text input during settings flows."""
    from utils.database import update_user, set_session as _set_session

    ctx = session.get("context", {})
    awaiting = ctx.get("awaiting_input")

    if awaiting == "country":
        update_user(user_id, country=message.strip())
        _set_session(user_id, last_intent="settings", context={})
        await update.message.reply_text(f"✅ Country updated to: {message.strip()}")

    elif awaiting == "currency":
        currency = message.strip().upper()[:3]
        update_user(user_id, home_currency=currency)
        _set_session(user_id, last_intent="settings", context={})
        await update.message.reply_text(f"✅ Home currency updated to: {currency}")

    elif awaiting == "dietary":
        items = [d.strip() for d in re.split(r"[,\n]", message) if d.strip()]
        update_user(user_id, dietary=items)
        _set_session(user_id, last_intent="settings", context={})
        dietary_str = ", ".join(items)
        await update.message.reply_text(f"✅ Dietary restrictions saved: {dietary_str}")

    else:
        # Not in a settings flow — process normally
        _set_session(user_id, last_intent=None, context={})


def _get_emergency_response(message: str, country: str) -> str:
    """Return a quick emergency response without waiting for Claude."""
    base = f"🆘 **Emergency info for {country}**\n\n"

    if country == "Japan":
        base += (
            "**Emergency numbers:**\n"
            "🚨 Police: **110**\n"
            "🚑 Ambulance / Fire: **119**\n"
            "📞 Japan Visitor Hotline: **0570-073-810** (24h, English)\n\n"
            "**If you lost your wallet:**\n"
            "→ Go to the nearest police box (交番, koban) — they handle lost & found\n"
            "→ Contact your bank immediately to freeze cards\n"
            "→ Your embassy can issue emergency travel documents\n\n"
            "**If you're sick:**\n"
            "→ Search 'English-speaking hospital near me'\n"
            "→ Major cities have JNTO tourist assistance at main stations\n"
            "→ Say: 「具合が悪いです」(Guai ga warui desu) = 'I don't feel well'\n\n"
            "**Useful phrase to show anyone:**\n"
            "🆘 助けてください (Tasukete kudasai) = Please help me"
        )
    else:
        base += (
            "📞 Contact local emergency services\n"
            "🏥 Find the nearest hospital\n"
            "🛂 Contact your country's embassy if you need consular help\n\n"
            "Ask me a more specific question and I'll give you targeted help."
        )

    return base
