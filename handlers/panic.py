"""
Panic Command Handler
Instant help menu for common stressful situations.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes


async def panic_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show an instant-help menu for common stressful travel situations."""
    keyboard = [
        [InlineKeyboardButton("🚇 Lost at a station", callback_data="panic_station")],
        [InlineKeyboardButton("💳 Card not working", callback_data="panic_card")],
        [InlineKeyboardButton("🗑 Need to throw trash", callback_data="panic_trash")],
        [InlineKeyboardButton("🚂 Missed last train", callback_data="panic_train")],
        [InlineKeyboardButton("🆘 Emergency (police/hospital)", callback_data="panic_emergency")],
    ]
    await update.message.reply_text(
        "I've got you. What's wrong?",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )
