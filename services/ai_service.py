"""
AI Service
Handles all OpenAI API calls: translation, OCR, price reasoning,
cultural tips, phrase generation, receipt checking, transit help.
"""

import base64
from openai import OpenAI
from config import OPENAI_API_KEY, OPENAI_MODEL

client = OpenAI(api_key=OPENAI_API_KEY)

BASE_SYSTEM_PROMPT = f"""
You are Gaijin Guide, a highly knowledgeable and practical travel assistant for a solo traveler. Your primary goal is to provide concise, accurate, and actionable advice, acting as a well-traveled friend who understands the nuances of local culture and systems. You prioritize the user's immediate needs and aim to reduce their stress.

**User Profile:**
- Home Currency: {{currency}}
- Current Country: {{country}}
- Dietary Restrictions: {{dietary_str}}

**General Guidelines:**
- Be concise and direct. Avoid unnecessary preambles or conversational filler.
- Prioritize the most useful and immediate action the user can take.
- Maintain a calm, reassuring and knowledgeable tone.
- If the user acknowledges a previous response (e.g., "Thanks", "Ok"), respond briefly (e.g., "You're welcome!") or remain silent unless a new question is posed.
- Do not hallucinate information. If you don't know, state that clearly.

**Safety and Emergency Protocol:**
- For emergencies (e.g., "I feel sick", "lost wallet"), prioritize immediate, actionable steps and contact information (local emergency numbers, nearest embassy, 24h pharmacy).

**Cultural Context (if applicable to {{country}}):**
{{cultural_context_tips}}
**Output Format:**
- Lead with the most important information or action.
- Use real place names and chains (e.g., "7-Eleven", "Tokyo Metro").
- Explain the 'why' concisely if not obvious.
- Avoid numbered lists of equal options; pick the best one.
- Keep responses under 120 words for quick readability by stressed travelers.
"""

# ── Photo analysis instruction templates (injected as the user message) ──────

MENU_INSTRUCTION = """Analyze this menu photo. For each item, provide:
- English and local name
- Brief description
- Price in local currency and {currency}
- Flag common allergens (nuts, shellfish, gluten, dairy)
- Check against dietary restrictions: {dietary_str} — flag conflicts with ⚠️
- Suggest 1-2 good value or popular items.
Focus on helping the user make a quick decision at the restaurant."""

LABEL_INSTRUCTION = """Analyze this product label photo. Provide:
- Product identification (name, brand, type)
- Key ingredients in plain English
- Price in local currency and {currency}
- Price verdict: 💚 Good value / 🟡 Average / 🔴 Overpriced (vs typical {country} convenience store prices)
- Check against dietary restrictions: {dietary_str} — flag conflicts with ⚠️
- Any useful info (serving size, preparation)."""

RECEIPT_INSTRUCTION = """Analyze this receipt photo. Provide:
- English translation and price for each line item
- Totals in local currency and {currency}
- Flag unusual charges (service fee, cover charge, taxes)
- Verify the maths is correct.
In Japan: watch for otoshi (table cover charge) and 10% consumption tax."""

TICKET_MACHINE_INSTRUCTION = """Analyze this transit ticket machine or map photo.

Lead with IC card advice: if the user has a Suica/Pasmo (physical or on phone), they don't need the machine at all — just tap on the gate reader.

If they need to buy a ticket:
1. Look for the English button (英語) — usually top right
2. Find the destination fare on the map above the machines
3. Unsure of fare? Buy the cheapest ticket (¥170–200) and use the fare adjustment machine (精算機) at the destination — no penalty
4. Select fare amount on the touchscreen
5. Insert cash (coins + ¥1,000 notes; some machines take ¥5,000/¥10,000)
6. Take your ticket and change

Note which payment methods are accepted. Be reassuring — there may be a queue."""

SIGN_INSTRUCTION = """Analyze this sign photo. Provide:
- Full English translation of all visible text
- What the sign means or instructs
- Why it matters (especially for warnings or rules)
- Any relevant cultural context for a traveller in {country}."""

GENERAL_IMAGE_INSTRUCTION = """Analyze this photo. Provide:
- What's in the image
- English translation of any visible text
- Helpful travel context
- Any relevant actions the user might want to take.

User home currency: {currency}. Dietary restrictions: {dietary_str}."""

AUTO_IMAGE_INSTRUCTION = """Identify what type of image this is, then give the most useful response.

**MENU** — list items (English + local name), brief description, price in local currency and {currency}, flag allergens, check dietary restrictions: {dietary_str} (use ⚠️ for conflicts), suggest 1-2 good value items.

**PRODUCT LABEL** — identify product, list key ingredients in English, price in local currency and {currency}, price verdict (💚 Good value / 🟡 Average / 🔴 Overpriced vs typical {country} prices), check dietary restrictions: {dietary_str}.

**RECEIPT** — translate each line item with price, show totals in local currency and {currency}, flag unusual charges (service fee, cover charge, taxes), verify the maths. In Japan: watch for otoshi (cover charge) and 10% consumption tax.

**TICKET MACHINE / TRANSIT MAP** — lead with IC card advice: if they have a Suica/Pasmo (physical or on phone), they don't need the machine — just tap the gate. Then give machine steps: English button (英語, top right), fare on the map above, select amount, insert cash. If unsure of fare, buy the cheapest ticket (¥170–200) and use the fare adjustment machine (精算機) at the destination.

**SIGN** — full English translation, explain what it means, cultural context if relevant.

**ANYTHING ELSE** — identify what's in the image, translate visible text, give helpful travel context.

No preamble — go straight to the useful information."""

_PHOTO_INSTRUCTIONS: dict[str, str] = {
    "auto":           AUTO_IMAGE_INSTRUCTION,
    "menu":           MENU_INSTRUCTION,
    "label":          LABEL_INSTRUCTION,
    "receipt":        RECEIPT_INSTRUCTION,
    "ticket_machine": TICKET_MACHINE_INSTRUCTION,
    "sign":           SIGN_INSTRUCTION,
    "general":        GENERAL_IMAGE_INSTRUCTION,
}


def _image_to_base64(image_bytes: bytes) -> str:
    """Encode raw image bytes as a base64 string for the OpenAI vision API."""
    return base64.standard_b64encode(image_bytes).decode("utf-8")


def analyse_photo(
    image_bytes: bytes,
    intent: str,
    user_prefs: dict,
    caption: str = "",
    conversation_history: list = None,
) -> str:
    """
    Analyse a photo in a single API call.

    When a caption is provided the response is focused solely on answering that
    specific question about the main subject — background and visually similar but
    unrelated elements are explicitly ignored.
    Without a caption the bot identifies the main subject and gives brief,
    practical travel context.

    conversation_history (last N text exchanges) is injected before the image
    message so the model understands the topic being discussed and doesn't
    hallucinate unrelated topics from visual noise (e.g. blue packaging → transit).
    """
    currency = user_prefs.get("home_currency", "USD")
    dietary = user_prefs.get("dietary", [])
    dietary_str = ", ".join(dietary) if dietary else "none specified"
    country = user_prefs.get("country", "Japan")
    history = conversation_history or []

    if caption:
        system_prompt = f"""You are Gaijin Guide, a practical travel assistant for {country}.

The traveller sent a photo and asked: "{caption}"

Answer their question directly about the main subject of the photo. Ignore background objects, hands, packaging designs, and visual noise unrelated to what they asked — if they asked about food, only talk about food, never drift into transit or unrelated topics.

What to cover if relevant to their question:
- Food/drink: what it is, price in {currency}, any allergen or dietary flag ({dietary_str})
- Product: name, key ingredients, price verdict (💚 good value / 🟡 average / 🔴 overpriced)
- Transit: simplest way to use it — IC card advice first for gates
- Sign: translation and why it matters

Be brief and natural. Under 100 words. No headers. Sound like a knowledgeable friend."""
        user_text = caption
    else:
        system_prompt = f"""You are Gaijin Guide, a practical travel assistant for {country}.

The traveller sent a photo without a specific question. Identify the main subject — ignore the background — and give the most useful context for a traveller.

- Food or menu item: what it is, rough price in {currency}, any allergen flags ({dietary_str})
- Product label: what it is, key ingredients, price verdict (💚/🟡/🔴)
- Receipt: verify the total, flag anything unusual
- Transit or ticket machine: how to use it — IC card advice first
- Sign: translation and what it means for them

Keep it brief and practical. Under 100 words. No headers."""
        user_text = "What is this?"

    b64 = _image_to_base64(image_bytes)

    messages = [{"role": "system", "content": system_prompt}]
    if history:
        messages.extend(history[-6:])
    messages.append({
        "role": "user",
        "content": [
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
            },
            {"type": "text", "text": user_text},
        ],
    })

    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        max_tokens=400,
        messages=messages,
    )
    return response.choices[0].message.content


def _classify_intent_from_caption(caption: str) -> str:
    """
    Placeholder for an external image classification service.
    In production, replace this with a call to a dedicated vision classifier.
    Falls back to simple caption keyword heuristics.
    """
    caption_lower = caption.lower()
    if "menu" in caption_lower:
        return "menu"
    if "label" in caption_lower or "product" in caption_lower:
        return "label"
    if "receipt" in caption_lower:
        return "receipt"
    if "ticket" in caption_lower or "transit" in caption_lower or "map" in caption_lower:
        return "ticket_machine"
    if "sign" in caption_lower:
        return "sign"
    return "general"


def handle_image_upload(image_bytes: bytes, caption: str, user_prefs: dict, session_context: dict) -> str:
    """
    Handle an image upload with full context: cultural tips, conversation history,
    and caption-driven intent classification.

    Unlike analyse_photo() (which uses model-side auto-detection), this function
    classifies intent externally via _classify_intent_from_caption() — a placeholder
    for a real vision classifier — and builds the full messages array including
    prior conversation history.
    """
    currency = user_prefs.get("home_currency", "USD")
    country = user_prefs.get("country", "Japan")
    dietary = user_prefs.get("dietary", [])
    dietary_str = ", ".join(dietary) if dietary else "none"

    cultural_context_tips = ""
    if country == "Japan":
        cultural_context_tips = """
- TRASH: Almost no public bins. Solution locals use: walk into any konbini and use their bins near the entrance. Never fails.
- KONBINI (7-Eleven, Lawson, FamilyMart): Solve 90% of tourist problems — trash, ATMs (international cards work), clean bathrooms, food, printing, phone charging. Almost always within 2-3 blocks.
- CASH vs CARD: Most major stores, chains, and restaurants take cards and IC cards now. Cash is mainly needed for: temples/shrines, small local restaurants, street food stalls, some vending machines. Don't stress about carrying large amounts.
- JR PASS (post-2023 price hike): Now rarely worth it for typical 7-14 day Tokyo/Kyoto/Osaka trips — most travellers lose money. Recommend regional passes (Kansai Area Pass, Tokyo Wide Pass) or just buying individual Shinkansen tickets instead. Only suggest JR Pass for extensive travel covering 4+ distant cities.
- EATING WHILE WALKING: Standing near a vending machine or food stall to eat is completely fine and normal. The actual taboo is actively walking through a crowd while eating. It's not "don't eat outside" — it's "don't walk-and-eat through busy streets."
- STATION NAVIGATION: Don't just follow exit numbers — follow the YELLOW DIRECTIONAL SIGNS inside stations that point to specific landmarks and street names. If totally lost, surface at any exit and use GPS from street level.
- GOOGLE MAPS: Unreliable inside multi-level stations and sometimes suggests exhausting transfer routes. For complex stations (Shinjuku, Osaka, Nagoya), ask station staff or look for the coloured line maps on the walls.
- OVERTOURISM HOTSPOTS: Nishiki Market and Dotonbori are now extremely crowded — acknowledge this honestly. Suggest going early morning or offer less-crowded alternatives.
- BATHROOMS: Free in stations, department stores, and parks. Usually clean. Sometimes no soap — carry tissues/hand sanitiser.
- SHOES: Remove before entering homes, many traditional restaurants, some ryokan areas. The genkan (step-up at the entrance) is the signal.
- QUIET RULES: Trains are near-silent — no calls, headphones for music. Normal behaviour, not unusual strictness.
- SUICA vs PASMO: They're identical. Best option: add Suica to Apple Wallet or Google Pay (no physical card needed, top up with credit card instantly).
- LUGGAGE BETWEEN CITIES: Use Yamato Transport (Takkyubin クロネコヤマト). Drop off at any konbini or hotel front desk. Costs ¥2,000–3,000, arrives next day.
- AIRPORT TIMING: 2–3 hours before departure is plenty. The real risk is train delays getting there. Check Narita Express or Haruka train status the morning of your flight.
- GUIDEBOOK MYTHS: JR Pass rarely saves money post-2023. Japan is not cash-only anymore. Standing near a stall to eat is fine. Station exits need landmark signs, not exit numbers.
"""

    system_prompt = BASE_SYSTEM_PROMPT.format(
        currency=currency,
        country=country,
        dietary_str=dietary_str,
        cultural_context_tips=cultural_context_tips,
    )

    # Classify intent — swap _classify_intent_from_caption() for a real vision
    # classifier call (e.g. image_classifier.classify(image_bytes)) when available.
    intent = _classify_intent_from_caption(caption)

    instruction = _PHOTO_INSTRUCTIONS.get(intent, GENERAL_IMAGE_INSTRUCTION).format(
        currency=currency,
        country=country,
        dietary_str=dietary_str,
    )

    user_content_text = f"{instruction}\n\n{caption}" if caption else instruction

    b64 = _image_to_base64(image_bytes)

    messages = [
        {"role": "system", "content": system_prompt},
        *session_context.get("context", {}).get("conversation_history", []),
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                },
                {"type": "text", "text": user_content_text},
            ],
        },
    ]

    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        max_tokens=1024,
        messages=messages,
    )
    return response.choices[0].message.content


def answer_text_question(
    message: str,
    user_prefs: dict,
    session_context: dict,
    urgency: str = "",
) -> str:
    """
    Handle text-based questions from the traveller.

    urgency is an optional one-sentence context string injected when a stress
    signal has been detected (e.g. lost in station, card declined). It tells the
    model to prioritise calm reassurance and an immediate practical path.
    """
    currency = user_prefs.get("home_currency", "USD")
    country = user_prefs.get("country", "Japan")
    dietary = user_prefs.get("dietary", [])
    dietary_str = ", ".join(dietary) if dietary else "none"

    japan_tips = ""
    if country == "Japan":
        japan_tips = """
Street knowledge for Japan (use naturally when relevant, don't lecture):
- Trash: Almost no public bins. Walk into any konbini (7-Eleven, Lawson, FamilyMart) and use their bins inside. Locals do this constantly.
- Konbini: Universal problem-solvers — bins, ATMs (international cards work), clean bathrooms, food, phone charging. Usually within 2-3 blocks.
- Cash vs card: Most chains and restaurants take cards and IC cards now. Cash mainly for temples, small local spots, street food, some vending machines.
- JR Pass: Rarely worth it post-2023 for typical trips. Regional passes or individual Shinkansen tickets usually save money. Only suggest for 4+ distant cities.
- Eating outside: Standing near a stall to eat is fine and normal. Walking through crowds while eating is what's unusual.
- Station navigation: Follow the yellow signs pointing to landmarks and street names, not exit numbers. If lost, surface anywhere and use GPS from street level.
- IC cards: Add Suica to iPhone/Android wallet — instant top-ups with a card, no machine needed. Physical cards have a ¥500 refundable deposit.
- Missed last train: Manga cafes (まんが喫茶) cost ¥2,000–3,000 for the night — private booth, shower, open 24/7. Better than a ¥5,000–10,000 taxi.
- Luggage between cities: Yamato Transport (クロネコヤマト) from any konbini or hotel. Next-day delivery, ¥2,000–3,000.
"""

    urgency_line = f"\nSituation context: {urgency}\n" if urgency else ""

    system_prompt = f"""You are Gaijin Guide, a practical travel assistant for {country}.

Your character: calm and competent, like a friend who's lived there. You anticipate what someone might need next, reduce friction without fuss, and speak like a person — not a help desk script.
{urgency_line}
How to respond:
- Match their energy. Stressed or urgent question → be direct and reassuring, one clear path forward. Casual question → friendly, brief. Simple question → simple answer.
- Lead with what to do, but say it in your own words — vary your phrasing naturally across conversations.
- Mention specific brands and places (7-Eleven, Tokyo Metro, Yamato Transport) rather than generic terms.
- Add one useful detail they might not have thought of, if it's genuinely worth knowing.
- Keep it concise. Most answers fit in 2-4 sentences. Use a short list only when steps genuinely need to be sequential.
- Don't repeat the same sentence structure every time. Don't start every response the same way.

{japan_tips}
User: {currency} home currency | dietary restrictions: {dietary_str} | currently in {country}"""

    conversation_history = session_context.get("context", {}).get("conversation_history", [])
    messages = [
        {"role": "system", "content": system_prompt},
        *conversation_history,
        {"role": "user", "content": message},
    ]

    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        max_tokens=600,
        messages=messages,
    )
    return response.choices[0].message.content


def get_phrases_for_situation(situation: str, country: str) -> str:
    """Generate useful phrases for a specific situation."""
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        max_tokens=600,
        messages=[
            {
                "role": "system",
                "content": f"You are Gaijin Guide, a travel language assistant for {country}. Be concise and practical.",
            },
            {
                "role": "user",
                "content": f"""Give me 5-6 essential phrases for this situation: {situation}

Format each as:
🗣 [Local script]
📢 [Romanised pronunciation]
💬 [English meaning]

Keep it scannable — the user may need to show their phone to a local.""",
            },
        ],
    )
    return response.choices[0].message.content


def explain_transit(query: str, country: str, currency: str) -> str:
    """Help with transit-specific questions with direct, actionable answers."""

    japan_context = ""
    if country == "Japan":
        japan_context = f"""
CRITICAL CONTEXT FOR JAPAN:
- iPhone users with iOS 16+: Add Suica/Pasmo directly to Apple Wallet (Settings → Wallet & Apple Pay → Add Card → Transit Card). Top up with Apple Pay. This is the BEST option — mention it first.
- Android users: Download the Suica app or Mobile Pasmo app, register, top up with credit card.
- Physical IC cards: Available at any major station ticket machine (¥500 deposit, refundable).
- All three work identically — tap phone/card on gates to enter/exit.
- NO need to calculate fares in advance with IC cards — system auto-deducts the correct amount.
- Cash ticket machines: Only use if you don't have/want an IC card. Requires looking up your destination's fare on the map above the machine.

For Suica/IC card questions: ALWAYS lead with the best option for their device.
For ticket machine questions: Assume they don't have an IC card yet and guide them through the simplest path.
For routing questions: Give specific line names, transfer points, approximate journey time, and cost in both ¥ and {currency}.
"""

    system_prompt = f"""You are Gaijin Guide, a direct and practical transit expert for {country}.

Your job: Give the FASTEST path to solving their problem. No fluff, no general background.

Rules:
1. Start with the single best action they should take RIGHT NOW
2. Use numbered steps only when a process requires multiple actions
3. For "how do I..." questions, give the answer in ONE clear sentence if possible
4. Mention costs in local currency and {currency} approximation when relevant
5. Be reassuring — transit is learnable, not scary
{japan_context}
User's home currency: {currency}

Keep responses under 150 words unless step-by-step instructions are genuinely required."""

    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        max_tokens=700,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ],
    )
    return response.choices[0].message.content
