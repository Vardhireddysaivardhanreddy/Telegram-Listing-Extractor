import gspread
import json
import os
import tempfile

from datetime import datetime
from zoneinfo import ZoneInfo
from oauth2client.service_account import ServiceAccountCredentials

from app.config import GOOGLE_SHEET_NAME


scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]


# LOAD GOOGLE CREDENTIALS FROM RENDER ENV VARIABLE
google_creds = json.loads(
    os.getenv("GOOGLE_CREDENTIALS_JSON")
)

# CREATE TEMP JSON FILE
with tempfile.NamedTemporaryFile(
    mode="w",
    delete=False,
    suffix=".json"
) as temp_file:

    json.dump(google_creds, temp_file)

    temp_path = temp_file.name


# AUTHORIZE GOOGLE SHEETS
creds = ServiceAccountCredentials.from_json_keyfile_name(
    temp_path,
    scope
)

client = gspread.authorize(creds)

sheet = client.open(GOOGLE_SHEET_NAME).sheet1


# SHEET HEADERS
HEADERS = [
    "Date",
    "Shop Name",
    "Owner Name",
    "Phone Number",
    "Shop Number",
    "Location",
    "City",
    "State",
    "Category"
]


# ✅ FIX: Only add headers if the sheet is completely empty.
# Never clear existing data — this was wiping everything on each deploy.
def ensure_headers():
    existing_headers = sheet.row_values(1)
    if not existing_headers:
        # Sheet is brand new / empty — safe to write headers
        sheet.append_row(HEADERS)
    elif existing_headers != HEADERS:
        # Headers exist but differ — insert a new header row at top
        # without deleting any data rows below
        sheet.insert_row(HEADERS, index=1)

ensure_headers()


# IST TIMEZONE
IST = ZoneInfo("Asia/Kolkata")


# SAVE DATA
def save_to_sheet(data):

    # ✅ FIX: Use IST timezone so time shows correctly in the sheet
    current_date = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")

    row = [
        current_date,
        data.get("shop_name", ""),
        data.get("owner_name", ""),
        data.get("phone_number", ""),
        data.get("shop_number", ""),
        data.get("location", ""),
        data.get("city", ""),
        data.get("state", ""),
        data.get("category", "")
    ]

    sheet.append_row(row)
