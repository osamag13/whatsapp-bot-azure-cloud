"""
Voice message handling: WhatsApp media download + transcription (Azure AI Speech).
"""
import os
import logging
import requests

logger = logging.getLogger(__name__)

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
AZURE_SPEECH_KEY = os.getenv("AZURE_SPEECH_KEY")
AZURE_SPEECH_REGION = os.getenv("AZURE_SPEECH_REGION")

# Azure Speech-to-Text ka simple REST endpoint auto language-detection support nahi karta,
# is liye hum audio ko dono candidate languages mein transcribe karte hain aur jis mein
# zyada confidence score aaye wo select karte hain. Isse Urdu aur English dono voice notes
# sahi tarah se samajh mein aati hain.
# NOTE: "ur-PK" sirf Text-to-Speech ke liye hai, STT transcription ke liye "ur-IN" use karein.
CANDIDATE_LANGUAGES = os.getenv("SPEECH_LANGUAGES", "ur-IN,en-US").split(",")

GRAPH_API_VERSION = "v20.0"


def get_media_url(media_id: str):
    """Step (a): Meta Graph API se media ka temporary download URL fetch karta hai."""
    url = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{media_id}"
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}

    response = requests.get(url, headers=headers, timeout=10)
    if response.status_code != 200:
        logger.error("Media URL fetch failed: %s", response.text)
        return None

    return response.json().get("url")


def download_media(media_url: str):
    """Step (b): Actual audio file download karta hai (auth header zaroori hai)."""
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}
    response = requests.get(media_url, headers=headers, timeout=20)

    if response.status_code != 200:
        logger.error("Media download failed: %s", response.text)
        return None

    return response.content


def _transcribe_with_language(audio_bytes: bytes, language: str):
    """Ek specific language locale ke sath transcription try karta hai.
    Returns (text, confidence) tuple, ya (None, 0) fail hone par.
    """
    url = (
        f"https://{AZURE_SPEECH_REGION}.stt.speech.microsoft.com"
        f"/speech/recognition/conversation/cognitiveservices/v1"
        f"?language={language}&format=detailed"
    )
    headers = {
        "Ocp-Apim-Subscription-Key": AZURE_SPEECH_KEY,
        # WhatsApp voice notes ogg/opus format mein aati hain, Azure isko direct accept karta hai
        "Content-Type": "audio/ogg; codecs=opus",
        "Accept": "application/json",
    }

    try:
        response = requests.post(url, headers=headers, data=audio_bytes, timeout=30)
    except requests.RequestException as e:
        logger.error("Azure Speech request failed for %s: %s", language, e)
        return None, 0

    if response.status_code != 200:
        logger.error("Azure Speech transcription failed for %s: %s", language, response.text)
        return None, 0

    result = response.json()

    if result.get("RecognitionStatus") != "Success":
        logger.warning("Azure Speech ne %s ke liye audio recognize nahi kiya: %s", language, result)
        return None, 0

    # format=detailed response NBest list mein confidence deta hai
    nbest = result.get("NBest", [])
    text = nbest[0].get("Display") if nbest else result.get("DisplayText", "")
    confidence = nbest[0].get("Confidence", 0) if nbest else 0

    return text.strip() if text else None, confidence


def transcribe_audio(audio_bytes: bytes):
    """Step (c): Audio ko har candidate language mein try karta hai aur jis mein
    sabse zyada confidence score aaye wo result return karta hai. Isse bot khud
    detect kar leta hai ke voice note Urdu mein hai ya English mein.
    Returns (text, detected_language) tuple, ya (None, None) fail hone par.
    """
    if not AZURE_SPEECH_KEY or not AZURE_SPEECH_REGION:
        logger.error("AZURE_SPEECH_KEY / AZURE_SPEECH_REGION set nahi hai — transcription skip ho gayi.")
        return None, None

    best_text, best_confidence, best_language = None, -1, None

    for language in CANDIDATE_LANGUAGES:
        language = language.strip()
        text, confidence = _transcribe_with_language(audio_bytes, language)
        if text and confidence > best_confidence:
            best_text, best_confidence, best_language = text, confidence, language

    if best_text:
        logger.info("Best transcription: language=%s confidence=%.2f", best_language, best_confidence)
        return best_text, best_language

    logger.warning("Koi bhi candidate language mein transcription successful nahi hui.")
    return None, None


def process_voice_message(media_id: str):
    """
    Step (d) tak ka poora pipeline:
    media_id -> download URL -> audio bytes -> transcribed text
    Returns (text, detected_language) tuple, ya (None, None) agar kisi step par fail ho jaye.
    """
    media_url = get_media_url(media_id)
    if not media_url:
        return None, None

    audio_bytes = download_media(media_url)
    if not audio_bytes:
        return None, None

    return transcribe_audio(audio_bytes)