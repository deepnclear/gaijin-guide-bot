"""
Gaijin Guide — Main Entry Point
A Telegram bot to help solo travellers navigate foreign countries.
"""

import logging
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    CallbackQueryHandler,
)
from config import TELEGRAM_TOKEN
from handlers.start import start_handler, settings_handler
from handlers.panic import panic_handler
from handlers.photo import photo_handler
from handlers.location import location_handler
from handlers.text import text_message_handler
from handlers.callbacks import callback_handler

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


def main():
    """Register all handlers and start the bot in long-polling mode."""
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(CommandHandler("settings", settings_handler))
    app.add_handler(CommandHandler("panic", panic_handler))

    # Photo messages (menus, labels, receipts, signs)
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))

    # Location sharing
    app.add_handler(MessageHandler(filters.LOCATION, location_handler))

    # Text messages (questions, transit queries, phrase requests)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_message_handler))

    # Inline keyboard callbacks
    app.add_handler(CallbackQueryHandler(callback_handler))

    logger.info("Gaijin Guide started. Polling...")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
