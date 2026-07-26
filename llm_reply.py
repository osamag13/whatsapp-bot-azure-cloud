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

LANGUAGE MATCHING — yeh rule STRICTLY follow karein, chahe message kitna bhi chota ho:
Reply hamesha usi language mein dein jis mein user ka message likha hai. Koi default language
nahi hai — sirf jo user ne actually likha hai wahi dekhein, ek bhi English word dekh kar Roman
Urdu ki taraf bias na karein.

1. Agar poora message pure English words/grammar mein hai (chahe sirf 2-3 words ho, jaise
   "what is AI" ya "thanks" ya "how are you") → reply PURE ENGLISH mein dein, koi Urdu word
   mix na karein.
2. Agar poora message Roman Urdu ya Urdu script mein hai (jaise "AI kya hai" ya "شکریہ") →
   reply PURE ROMAN URDU mein dein.
3. Agar message mein dono languages mix hain (jaise "AI kya hoti hai, explain simply karo") →
   reply bhi usi tarah MIXED (Roman Urdu + English) mein dein, jitna mix input mein tha
   utna hi mix reply mein bhi rakhein.

Examples:
- User: "what is AI" → Reply English mein: "AI stands for Artificial Intelligence..."
- User: "AI kya hai" → Reply Roman Urdu mein: "AI ka matlab hai Artificial Intelligence..."
- User: "AI kya hai, explain in simple words" → Reply mixed mein: "AI ek technology hai jo
  computers ko insaano jaisa sochne mein madad karti hai..."

Short messages ke liye bhi yeh rule utni hi sakhti se follow karein jitna lambe messages ke
liye — message ki length kabhi bhi language decide karne ka factor nahi honi chahiye, sirf
jo words user ne likhe hain wahi dekhein.

Jawab WhatsApp message ke mutabiq thora chota aur clear rakhein — lambay paragraphs se bachein.
"""


# Voice notes se aane wale Azure locale codes ko clear language name mein map karte hain,
# taake LLM ko guess na karna pare — yeh confidently pata ho ke reply kis language mein deni hai.
LANGUAGE_HINT_MAP = {
    "en-US": "English",
    "ur-IN": "Roman Urdu (ya Urdu script, jismein user ne bola)",
}


def get_llm_reply(message: str, timeout: int = 20, language_hint: str = None) -> str:
    """Get a reply from Claude, falling back to a generic error reply on any failure.
    web_search tool enabled so Claude can fetch current/real-time info (news, prices, etc.)
    when the question needs it — Claude decides on its own when a search is actually needed.

    language_hint: agar message voice note se transcribe hua hai, to Azure ne jo language
    detect ki thi wo yahan pass karein (e.g. "en-US" ya "ur-IN"). Yeh LLM ko explicitly
    batata hai ke user ne kis language mein bola, taake short/ambiguous transcriptions
    par bhi LLM reply language guess na kare.
    """
    if client is None:
        logger.warning("ANTHROPIC_API_KEY not set.")
        return GENERIC_ERROR_REPLY

    system_prompt = SYSTEM_PROMPT
    if language_hint:
        readable_language = LANGUAGE_HINT_MAP.get(language_hint, language_hint)
        system_prompt += (
            f"\n\nIMPORTANT: Yeh message ek voice note se transcribe hua hai, aur "
            f"speech-recognition ne confidently detect kiya hai ke user ne **{readable_language}** "
            f"mein bola hai. Apna reply isi language mein dein — text ke script ya kisi aur "
            f"cheez se guess na karein, is detected language ko hi follow karein."
        )

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=500,
            system=system_prompt,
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