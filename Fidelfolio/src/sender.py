"""
Message Sender — Twilio SMS Integration
-----------------------------------------
Sends real SMS messages via Twilio API.
Requires TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER in .env
"""

import os
from dotenv import load_dotenv
from logger import log_event

load_dotenv()

TWILIO_ACCOUNT_SID  = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN   = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_FROM_NUMBER  = os.getenv("TWILIO_FROM_NUMBER")   # e.g. +14155552671


def send_message(row: dict) -> bool:
    """
    Send an SMS to the recipient using Twilio.
    Returns True on success, raises Exception on failure.
    """
    name    = row.get("Name", "Unknown")
    mobile  = str(row.get("Mobile", "")).strip()
    message = str(row.get("Message", "")).strip()

    # Format numbers to E.164 (+91 prefix for Indian numbers)
    if not mobile.startswith("+"):
        mobile = "+91" + mobile

    from_number = TWILIO_FROM_NUMBER
    if from_number and not from_number.startswith("+"):
        from_number = "+91" + from_number

    print(f"  Sending SMS to {name} ({mobile})")

    # --- Twilio Send ---
    try:
        from twilio.rest import Client

        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

        sms = client.messages.create(
            body=message,
            from_=from_number,
            to=mobile
        )

        print(f"  ✅ SMS sent! SID: {sms.sid}")
        log_event(f"SMS sent to {name} ({mobile}) — SID: {sms.sid}")
        return True

    except Exception as e:
        print(f"  ❌ SMS failed for {name} ({mobile}): {e}")
        log_event(f"SMS failed for {name} ({mobile}): {e}")
        raise   # re-raise so scheduler catches it and marks "Failed"