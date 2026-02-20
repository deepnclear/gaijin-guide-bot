"""
Photo Handler
User sends a photo — single API call detects type and returns analysis.
"""

import logging

from telegram import Update
from telegram.ext import ContextTypes
from utils.database import get_user, get_session, set_session
from services.ai_service import analyse_photo

logger = logging.getLogger(__name__)


async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Download the photo, run vision analysis, and reply with the result."""
    user_id = update.effective_user.id
    user = get_user(user_id)
    session = get_session(user_id)

    thinking_msg = await update.message.reply_text("📸 Got it, analysing...")

    try:
        photo = update.message.photo[-1]
        caption = update.message.caption or ""
        photo_file = await context.bot.get_file(photo.file_id)
        image_bytes = bytes(await photo_file.download_as_bytearray())

        conversation_history = session.get("context", {}).get("conversation_history", [])
        response = analyse_photo(image_bytes, "auto", user, caption, conversation_history)

        # Store a text summary of the photo exchange so future messages have topic context.
        # We store the caption (or a placeholder) rather than the image bytes.
        history = (conversation_history + [
            {"role": "user", "content": f"[photo] {caption}" if caption else "[photo]"},
            {"role": "assistant", "content": response},
        ])[-10:]
        set_session(user_id, last_intent="photo", context={"conversation_history": history})

        await thinking_msg.edit_text(response, parse_mode="Markdown")

    except Exception:
        logger.exception("Photo analysis failed for user %s", user_id)
        await thinking_msg.edit_text(
            "Sorry, I had trouble analysing that photo. "
            "Try sending a clearer, well-lit image, or describe what you need help with in text."
        )
