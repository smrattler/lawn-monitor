import os
import base64
import requests
from flask import Flask, request, Response
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client

app = Flask(__name__)

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.environ.get("TWILIO_PHONE_NUMBER")

LAWN_PROMPT = """You are an expert turfgrass specialist for Bermuda grass in South Central Texas (Seguin/Gonzales area). 
Analyze this lawn photo and provide:

1. OVERALL CONDITION (1-2 sentences)
2. ISSUES SPOTTED (bare patches, discoloration, weeds, disease, drought stress, etc.)
3. TODAY'S ACTION ITEMS (specific, practical steps the homeowner should take today or this week)
4. WATERING ADVICE (based on what you see and typical May-June Texas heat)

Keep the response under 300 words. Be direct and practical. This is a Wyze camera lawn photo taken in the morning.
Use plain text only - no markdown, no asterisks, no bullet symbols. Use simple numbered lists."""


@app.route("/sms", methods=["POST"])
def sms_reply():
    num_media = int(request.form.get("NumMedia", 0))
    from_number = request.form.get("From", "")

    resp = MessagingResponse()

    if num_media == 0:
        resp.message("Hi! Send me a photo of your lawn and I'll analyze your Bermuda grass and tell you what to do today.")
        return Response(str(resp), mimetype="text/xml")

    try:
        media_url = request.form.get("MediaUrl0")
        auth = (TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        media_response = requests.get(media_url, auth=auth)
        image_data = base64.standard_b64encode(media_response.content).decode("utf-8")
        content_type = media_response.headers.get("Content-Type", "image/jpeg")

        anthropic_response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 1024,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": content_type,
                                    "data": image_data,
                                },
                            },
                            {"type": "text", "text": LAWN_PROMPT},
                        ],
                    }
                ],
            },
        )

        result = anthropic_response.json()
        analysis = result["content"][0]["text"]

        # Twilio SMS limit is 1600 chars - split if needed
        if len(analysis) <= 1550:
            resp.message(analysis)
        else:
            resp.message(analysis[:1550])

    except Exception as e:
        resp.message(f"Sorry, something went wrong analyzing your lawn photo. Please try again. Error: {str(e)[:100]}")

    return Response(str(resp), mimetype="text/xml")


@app.route("/", methods=["GET"])
def home():
    return "Lawn Monitor is running! Text a photo to your Twilio number for Bermuda grass analysis."


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
