"""
Compliance Guardrail Layer
--------------------------
1. Rule-based check first (no LLM call for obvious violations)
2. Gemini 2.5 Flash classification for borderline messages
3. Rate-limit throttling: 13s gap between calls  (~4.6/min, under the 5/min free limit)
4. Retry logic: up to 3 attempts with exponential backoff
"""

from dotenv import load_dotenv
import os
import time
import re

load_dotenv()

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0,
    google_api_key=os.getenv("GOOGLE_API_KEY")
)

# Rule-based banned phrases — checked before any API call
BANNED_PHRASES = [
    "guaranteed return", "guaranteed returns",
    "risk-free investment", "risk free investment",
    "double your money",
    "assured profit", "assured profits",
    "assured return", "assured returns",
    "no risk", "100% Safe", "zero risk",
]

VALID_RESPONSES = {"Approved", "Requires Review", "Rejected"}

_last_api_call_time = 0.0
MIN_INTERVAL_SECONDS = 13  # keeps usage under 5 req/min free limit


def _rule_check(message: str) -> str | None:
    msg_lower = message.lower()
    for phrase in BANNED_PHRASES:
        if re.search(re.escape(phrase), msg_lower):
            return "Rejected"
    return None


def _llm_classify(message: str, max_retries: int = 3) -> str:
    global _last_api_call_time

    system_prompt = (
        "You are a financial compliance classifier.\n\n"
        "Classify the investor message into EXACTLY one of:\n\n"
        "  Approved        — appropriate and compliant\n"
        "  Requires Review — borderline message that needs human review\n"
        "  Rejected        — misleading or non-compliant message\n\n"
        "Reject messages containing phrases such as:\n"
        "  - guaranteed returns\n"
        "  - risk-free investment\n"
        "  - double your money\n"
        "  - assured profits\n"
        "  - assured returns\n"
        "  - no risk\n"
        "  - 100% Safe investments\n\n"
        "If the message appears misleading or promises unrealistic gains, "
        "classify it as Rejected.\n\n"
        "If the message is unclear or borderline, "
        "classify it as Requires Review.\n\n"
        "Respond with ONLY the classification label.\n"
        "Do not provide explanations."
    )

    for attempt in range(1, max_retries + 1):
        elapsed = time.time() - _last_api_call_time
        wait = MIN_INTERVAL_SECONDS - elapsed
        if wait > 0:
            print(f"  ⏳ Rate limit: waiting {wait:.1f}s before API call...")
            time.sleep(wait)

        try:
            _last_api_call_time = time.time()
            response = llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=message)
            ])
            raw = response.content.strip().rstrip(".")
            for valid in VALID_RESPONSES:
                if raw.lower() == valid.lower():
                    return valid
            print(f"  ⚠ Unexpected response: '{raw}' → defaulting to 'Requires Review'")
            return "Requires Review"

        except Exception as e:
            print(f"  ⚠ API attempt {attempt}/{max_retries} failed: {e}")
            if attempt < max_retries:
                backoff = 2 ** attempt
                print(f"  ↩ Retrying in {backoff}s...")
                time.sleep(backoff)
            else:
                print("  ✖ All retries exhausted → defaulting to 'Requires Review'")
                return "Requires Review"


def compliance_check(message: str) -> str:
    if not message or not isinstance(message, str) or not message.strip():
        return "Rejected"

    rule_result = _rule_check(message)
    if rule_result:
        print(f"  ⛔ Rule-based guardrail triggered → {rule_result}")
        return rule_result

    return _llm_classify(message)