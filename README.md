# 🗾 Gaijin Guide

A Telegram bot for solo travellers navigating foreign countries. Built to be minimal, fast to set up, and genuinely useful when you're standing at a train machine with a queue behind you.

## What it does

**Send a photo of:**
- 📸 A menu → Get every item translated, described, priced in your currency, allergens flagged
- 🏷 A supermarket label → Ingredient list, price verdict (good value / average / overpriced)
- 🧾 A receipt → Line-by-line breakdown, maths check, flags suspicious charges
- 🎫 A ticket machine → Step-by-step instructions, which buttons to press
- 🪧 Any sign → Instant translation with context

**Ask anything in plain text:**
- "How do I buy a Suica card?"
- "How do I ask for a vegetarian option in Japanese?"
- "I lost my wallet — what do I do?"
- "How much should ramen cost?"

**Share your location to find:**
- ☕ Cafes
- 🛒 Supermarkets
- 🏪 Convenience stores
- 💊 Pharmacies
- 🚇 Train stations
- 💴 ATMs
- 🏥 Hospitals

---

## BotFather setup copy

Once your bot is running, paste these into BotFather:

**`/setdescription`**
```
Gaijin Guide — your pocket companion for navigating Japan and beyond.

Point your camera at any menu, label, receipt, ticket machine or sign and I'll tell you everything you need to know. Ask me anything in plain English.
```

**`/setabouttext`**
```
Solo travel, less stress. Translate menus, decode ticket machines, find nearby places, get emergency help. Your calm guide to anywhere unfamiliar.
```

**`/setcommands`**
```
start - Welcome message and feature overview
settings - Set your home currency and dietary restrictions
panic - Instant help for common situations (lost, card issues, missed train)
```

---

## Setup (15 minutes)

### 1. Prerequisites
- Python 3.9+
- A Telegram account

### 2. Get your API keys

**Telegram Bot Token** (free)
1. Open Telegram, search for `@BotFather`
2. Send `/newbot`, follow prompts, copy the token

**OpenAI API Key** (pay-per-use, ~$0.01 per photo analysis)
1. Sign up at [platform.openai.com](https://platform.openai.com)
2. Create an API key

**Google Places API Key** (optional, for "find nearby" feature)
1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Enable the "Places API"
3. Create an API key
4. Free tier: 1,000 requests/month

### 3. Install and run

```bash
# Clone or download this project
cd gaijin_guide

# Create a virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up your environment
cp .env.example .env
# Edit .env and add your API keys

# Run the bot
python bot.py
```

That's it. The bot will start polling and you'll see `Gaijin Guide started. Polling...` in the terminal.

---

## Deploy to the cloud (optional)

For running 24/7 without keeping your laptop on.

### Railway (easiest, ~$5/month)
```bash
# Install Railway CLI
npm install -g @railway/cli

railway login
railway init
railway up
```
Set your environment variables in the Railway dashboard.

### Fly.io (free tier available)
```bash
# Install flyctl
curl -L https://fly.io/install.sh | sh

fly launch
fly secrets set TELEGRAM_TOKEN=xxx OPENAI_API_KEY=xxx
fly deploy
```

---

## Project structure

```
gaijin_guide/
├── bot.py                    # Entry point
├── config.py                 # Environment config
├── requirements.txt
├── .env.example
│
├── handlers/
│   ├── start.py              # /start, /settings
│   ├── panic.py              # /panic command — instant situational help
│   ├── photo.py              # Photo analysis (core feature)
│   ├── location.py           # Location sharing → nearby search
│   ├── text.py               # Text message routing
│   └── callbacks.py          # Inline keyboard button presses
│
├── services/
│   ├── ai_service.py         # All OpenAI API calls
│   └── places_service.py     # Google Places API
│
└── utils/
    └── database.py           # SQLite for user preferences
```

---

## Costs (rough estimates)

For personal use (50-100 queries/day):
- **OpenAI (gpt-4o-mini)**: ~$2-5/month (photo analysis is ~$0.01-0.03/image)
- **Telegram**: Free
- **Google Places**: Free (1,000 queries/month free tier)
- **Hosting**: $0-5/month (Railway/Fly.io)

**Total: ~$2-10/month for personal use**

---

## Extending it

Want to add a new feature? The pattern is simple:
1. Add a new handler in `handlers/` or a new function in `services/ai_service.py`
2. Register it in `bot.py`

Good next features to build:
- Audio pronunciation output (OpenAI TTS or gTTS)
- Offline phrase card PDF generation
- Daily budget tracker
- Currency conversion with live rates
- NAVITIME API for detailed Japan transit routing

---

## Troubleshooting

**Bot doesn't respond to photos**
→ Check your `OPENAI_API_KEY` is set correctly in `.env`

**"Find nearby" shows a fallback message**
→ Add `GOOGLE_PLACES_API_KEY` to your `.env` — the bot works without it but can't search places

**Bot stops after a few hours**
→ You need to deploy it to a cloud server for 24/7 uptime

**Telegram says "Forbidden"**
→ Start a conversation with your bot first (send `/start`) before testing
