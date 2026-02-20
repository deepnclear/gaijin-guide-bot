"""
Configuration - loads from environment variables.
Copy .env.example to .env and fill in your keys.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# Required
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Optional but recommended
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY", "")

# Bot behaviour defaults
DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "English")
DEFAULT_CURRENCY = os.getenv("DEFAULT_CURRENCY", "USD")
DEFAULT_COUNTRY = os.getenv("DEFAULT_COUNTRY", "Japan")

# OpenAI model
OPENAI_MODEL = "gpt-4o-mini"

if not TELEGRAM_TOKEN:
    raise ValueError("TELEGRAM_TOKEN is not set in your .env file")
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY is not set in your .env file")
