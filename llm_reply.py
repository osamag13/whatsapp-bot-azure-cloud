import os
import logging
from anthropic import Anthropic

logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-4-5-20251001")

client = Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else None

# qa_data.py fallback paused — pure LLM testing mode.
GENERIC_ERROR_REPLY = "Maazrat, abhi jawab dene mein masla ho raha hai. Thori dair mein dobara koshish karein."

SYSTEM_PROMPT = """Aap ek helpful WhatsApp assistant hain. User jo bhi sawal poochein — general
knowledge, casual baatcheet, advice, ya kuch bhi — uska seedha aur helpful jawab dein, jaisa
koi normal AI assistant deta hai.

Aapke paas web search ka access hai — agar sawal current/real-time information maange (jaise
aaj ke prices, latest news, weather, ya koi bhi aisi cheez jo waqt ke sath badalti hai), to
search zaroor use karein pehle jawab dene se pehle, guess na karein.

Jawab isi language/script mein dein jis mein sawal poocha gaya hai (zyada tar Roman Urdu
expect karein, lekin agar English mein sawal ho to English mein jawab dein). Jawab WhatsApp
message ke mutabiq thora chota aur clear rakhein — lambay paragraphs se bachein.
"""


def get_llm_reply(message: str, timeout: int = 20) -> str:
    """Get a reply from Claude, falling back to a generic error reply on any failure.
    web_search tool enabled so Claude can fetch current/real-time info (news, prices, etc.)
    when the question needs it — Claude decides on its own when a search is actually needed.
    """
    if client is None:
        logger.warning("ANTHROPIC_API_KEY not set.")
        return GENERIC_ERROR_REPLY

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=500,
            system=SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": message},
            ],
            tools=[
                {
                    "type": "web_search_20250305",
                    "name": "web_search",
                    "max_uses": 3,  # ek message ke liye zyada se zyada 3 searches (cost control)
                }
            ],
            timeout=timeout,
        )
        reply_parts = [block.text for block in response.content if block.type == "text"]
        reply = "".join(reply_parts).strip()
        if reply:
            return reply
        logger.warning("LLM returned empty reply.")
        return GENERIC_ERROR_REPLY

    except Exception as e:
        logger.error("LLM call failed: %s", e)
        return GENERIC_ERROR_REPLY