import os
import json
import requests

from app.config import TELEGRAM_BOT_TOKEN
from app.utils import download_file, send_message
from app.extractor import extract_details
from app.sheets import save_to_sheet

import google.generativeai as genai


# ------------------------------------------------------------------ #
#  HELPERS
# ------------------------------------------------------------------ #

def _save_many(records, chat_id, source_label):
    """
    Save each record individually.
    If one record fails, log it and continue — never crash the server.
    """
    saved = 0
    failed = 0

    for i, record in enumerate(records):
        try:
            save_to_sheet(record)
            saved += 1
        except Exception as e:
            failed += 1
            print(f"[{source_label}] ❌ Record {i+1} failed to save: {e}")

    print(f"[{source_label}] ✅ {saved} saved, ❌ {failed} failed.")

    if saved > 0 and failed == 0:
        send_message(chat_id, f"✅ {source_label} processed — {saved} listing(s) saved to sheet!")
    elif saved > 0 and failed > 0:
        send_message(chat_id, f"⚠️ {source_label} processed — {saved} saved, {failed} could not be saved.")
    else:
        send_message(chat_id, f"❌ {source_label} processed but no listings could be saved. Please try again.")


def _download_telegram_file(file_id, suffix=".bin"):
    """Resolve a Telegram file_id to a local temp file and return its path."""

    file_info_url = (
        f"https://api.telegram.org/bot"
        f"{TELEGRAM_BOT_TOKEN}/getFile?file_id={file_id}"
    )

    file_info = requests.get(file_info_url).json()
    file_path = file_info["result"]["file_path"]

    telegram_file_url = (
        f"https://api.telegram.org/file/bot"
        f"{TELEGRAM_BOT_TOKEN}/{file_path}"
    )

    os.makedirs("uploads", exist_ok=True)
    local_path = f"uploads/{file_id}{suffix}"
    download_file(telegram_file_url, local_path)
    return local_path


def _normalise(result):
    """Always return a list of dicts regardless of what Gemini returned."""
    if isinstance(result, dict):
        return [result]
    if isinstance(result, list):
        return result
    return []


# ------------------------------------------------------------------ #
#  TEXT EXTRACTION
# ------------------------------------------------------------------ #

def extract_from_text(text):
    prompt = f"""
    This text may contain ONE or MULTIPLE business listings.

    Extract ALL listings and return them as a JSON array.

    Each object must have:
    - shop_name
    - owner_name
    - phone_number
    - shop_number
    - location
    - city
    - state
    - category

    Rules:
    - Return a JSON ARRAY even for a single listing.
    - Detect city and state from address if possible.
    - If a listing has two phones, put the first in phone_number, second in shop_number.
    - If a field is unavailable return null.
    - Return valid JSON only.

    Text:
    {text}
    """
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(
        prompt,
        generation_config={"response_mime_type": "application/json"}
    )
    return _normalise(json.loads(response.text))


# ------------------------------------------------------------------ #
#  PDF EXTRACTION
# ------------------------------------------------------------------ #

def extract_from_pdf(file_path):
    model = genai.GenerativeModel("gemini-2.5-flash")

    with open(file_path, "rb") as f:
        pdf_data = f.read()

    prompt = """
    This PDF may contain ONE or MULTIPLE business listings.

    Extract ALL listings and return them as a JSON array.

    Each object must have:
    - shop_name
    - owner_name
    - phone_number
    - shop_number
    - location
    - city
    - state
    - category

    Rules:
    - Return a JSON ARRAY even for a single listing.
    - Detect city and state from address if possible.
    - If a listing has two phones, put the first in phone_number, second in shop_number.
    - If a field is unavailable return null.
    - Return valid JSON only.
    """

    response = model.generate_content(
        [prompt, {"mime_type": "application/pdf", "data": pdf_data}],
        generation_config={"response_mime_type": "application/json"}
    )
    return _normalise(json.loads(response.text))


# ------------------------------------------------------------------ #
#  VCF EXTRACTION
# ------------------------------------------------------------------ #

def extract_from_vcf(file_path):
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        vcf_text = f.read()

    prompt = f"""
    The following is a vCard (.vcf) file. It may contain ONE or MULTIPLE contacts.

    Extract ALL contacts as a JSON array of business listings.

    Each object must have:
    - shop_name       (ORG or FN if it looks like a business)
    - owner_name      (FN / N fields)
    - phone_number    (TEL — first number)
    - shop_number     (TEL — second number if present, else null)
    - location        (ADR street + locality)
    - city            (ADR locality)
    - state           (ADR region)
    - category        (TITLE or NOTE trade/category, else null)

    Rules:
    - Return a JSON ARRAY even for a single contact.
    - If a field is unavailable return null.
    - Return valid JSON only.

    vCard content:
    {vcf_text}
    """
    model = genai.GenerativeModel("gemini-2.5-flash")
    response = model.generate_content(
        prompt,
        generation_config={"response_mime_type": "application/json"}
    )
    return _normalise(json.loads(response.text))


# ------------------------------------------------------------------ #
#  MAIN UPDATE HANDLER
# ------------------------------------------------------------------ #

def process_telegram_update(update):
    """
    Top-level handler — fully wrapped in try/except.
    Any unhandled error is logged but never crashes the server.
    """
    try:
        message = update.get("message")
        if not message:
            return

        chat_id = message.get("chat", {}).get("id")

        # ---- IMAGE (compressed photo) -------------------------------- #
        photos = message.get("photo")
        if photos:
            try:
                file_id = photos[-1]["file_id"]
                local_path = _download_telegram_file(file_id, suffix=".jpg")
                records = extract_details(local_path)
                _save_many(records, chat_id, "Image")
            except Exception as e:
                print(f"[Image] ❌ Processing failed: {e}")
                send_message(chat_id, "❌ Could not process the image. Please try again.")
            return

        # ---- DOCUMENT (PDF / VCF / image-as-file) -------------------- #
        document = message.get("document")
        if document:
            file_id = document["file_id"]
            file_name = document.get("file_name", "").lower()
            mime_type = document.get("mime_type", "")

            try:
                if file_name.endswith(".pdf") or mime_type == "application/pdf":
                    local_path = _download_telegram_file(file_id, suffix=".pdf")
                    records = extract_from_pdf(local_path)
                    _save_many(records, chat_id, "PDF")

                elif file_name.endswith(".vcf") or mime_type in ("text/vcard", "text/x-vcard"):
                    local_path = _download_telegram_file(file_id, suffix=".vcf")
                    records = extract_from_vcf(local_path)
                    _save_many(records, chat_id, "VCF")

                elif mime_type.startswith("image/"):
                    ext = "." + mime_type.split("/")[-1]
                    local_path = _download_telegram_file(file_id, suffix=ext)
                    records = extract_details(local_path)
                    _save_many(records, chat_id, "Image")

                else:
                    send_message(
                        chat_id,
                        "⚠️ Unsupported file type. Please send a JPG/PNG image, PDF, or VCF file."
                    )
            except Exception as e:
                print(f"[Document:{file_name}] ❌ Processing failed: {e}")
                send_message(chat_id, f"❌ Could not process the file '{file_name}'. Skipping it.")
            return

        # ---- PLAIN TEXT ---------------------------------------------- #
        text = message.get("text")
        if text:
            try:
                records = extract_from_text(text)
                _save_many(records, chat_id, "Text")
            except Exception as e:
                print(f"[Text] ❌ Processing failed: {e}")
                send_message(chat_id, "❌ Could not process the text. Please try again.")

    except Exception as e:
        # Absolute last-resort catch — server must never go down
        print(f"[Webhook] ❌ Unexpected error: {e}")
