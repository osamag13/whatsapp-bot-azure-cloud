import os
import logging
from flask import Flask, request, jsonify
import requests
from dotenv import load_dotenv

from llm_reply import get_llm_reply
from voice_handler import process_voice_message

load_dotenv()

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "change_this_token")
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")

GRAPH_API_VERSION = "v20.0"
GRAPH_API_URL = f"https://graph.facebook.com/{GRAPH_API_VERSION}/{PHONE_NUMBER_ID}/messages"

seen_senders = set()


@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        logger.info("Webhook verified successfully.")
        return challenge, 200
    else:
        logger.warning("Webhook verification failed.")
        return "Verification failed", 403


@app.route("/webhook", methods=["POST"])
def receive_message():
    data = request.get_json()
    logger.info("Incoming payload: %s", data)

    try:
        entry = data["entry"][0]
        changes = entry["changes"][0]
        value = changes["value"]

        if "messages" not in value:
            return jsonify({"status": "ok"}), 200

        message_obj = value["messages"][0]
        sender_number = message_obj["from"]
        message_type = message_obj["type"]

        incoming_text = ""
        detected_language = None

        if message_type == "text":
            incoming_text = message_obj["text"]["body"]

        elif message_type == "audio":
            media_id = message_obj["audio"]["id"]
            logger.info("Voice note received from %s, transcribing...", sender_number)
            transcribed_text, detected_language = process_voice_message(media_id)

            if transcribed_text:
                logger.info("Transcribed text: %s (language: %s)", transcribed_text, detected_language)
                incoming_text = transcribed_text
            else:
                send_whatsapp_message(
                    sender_number,
                    "Sorry, aapki voice note samajh nahi payi. Please dobara try karein ya text mein likh kar bhejein.",
                )

        # NOTE: qa_data.py welcome message paused for now — pure LLM testing mode.
        # if sender_number not in seen_senders:
        #     seen_senders.add(sender_number)
        #     send_whatsapp_message(sender_number, WELCOME_MESSAGE)

        if incoming_text:
            reply_text = get_llm_reply(incoming_text, language_hint=detected_language)
            send_whatsapp_message(sender_number, reply_text)

    except (KeyError, IndexError) as e:
        logger.warning("Payload structure mismatch or non-message event: %s", e)

    return jsonify({"status": "ok"}), 200


def send_whatsapp_message(to_number: str, message_text: str):
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": message_text},
    }

    response = requests.post(GRAPH_API_URL, headers=headers, json=payload, timeout=10)

    if response.status_code != 200:
        logger.error("Failed to send message: %s", response.text)
    else:
        logger.info("Message sent to %s successfully.", to_number)

    return response


@app.route("/", methods=["GET"])
def health_check():
    return "WhatsApp Q&A Bot is running.", 200

@app.route("/debug-token", methods=["GET"])
def debug_token():
    token = WHATSAPP_TOKEN or ""
    return {
        "length": len(token),
        "starts_with": token[:15],
        "ends_with": token[-15:],
        "phone_id": PHONE_NUMBER_ID
    }, 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)