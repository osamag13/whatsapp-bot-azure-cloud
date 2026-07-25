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

# Voice notes yahan ki majority Roman Urdu/Urdu mein hongi is liye default ur-PK rakha hai.
# Agar zyada tar log English mein bolte hain to yeh "en-US" kar dein.
SPEECH_LANGUAGE = os.getenv("SPEECH_LANGUAGE", "ur-PK")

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


def transcribe_audio(audio_bytes: bytes):
    """Step (c): Azure AI Speech REST API se audio ko text mein transcribe karta hai."""
    if not AZURE_SPEECH_KEY or not AZURE_SPEECH_REGION:
        logger.error("AZURE_SPEECH_KEY / AZURE_SPEECH_REGION set nahi hai — transcription skip ho gayi.")
        return None

    url = (
        f"https://{AZURE_SPEECH_REGION}.stt.speech.microsoft.com"
        f"/speech/recognition/conversation/cognitiveservices/v1"
        f"?language={SPEECH_LANGUAGE}"
    )
    headers = {
        "Ocp-Apim-Subscription-Key": AZURE_SPEECH_KEY,
        # WhatsApp voice notes ogg/opus format mein aati hain, Azure isko direct accept karta hai
        "Content-Type": "audio/ogg; codecs=opus",
        "Accept": "application/json",
    }

    response = requests.post(url, headers=headers, data=audio_bytes, timeout=30)

    if response.status_code != 200:
        logger.error("Azure Speech transcription failed: %s", response.text)
        return None

    result = response.json()

    if result.get("RecognitionStatus") != "Success":
        logger.warning("Azure Speech ne audio recognize nahi kiya: %s", result)
        return None

    return result.get("DisplayText", "").strip()


def process_voice_message(media_id: str):
    """
    Step (d) tak ka poora pipeline:
    media_id -> download URL -> audio bytes -> transcribed text
    Returns None agar kisi step par fail ho jaye.
    """
    media_url = get_media_url(media_id)
    if not media_url:
        return None

    audio_bytes = download_media(media_url)
    if not audio_bytes:
        return None

    return transcribe_audio(audio_bytes)
