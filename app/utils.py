import requests

from app.config import TELEGRAM_BOT_TOKEN


def download_file(file_url, file_path):
    """Download any file from a URL and save it locally."""

    response = requests.get(file_url)
    response.raise_for_status()

    with open(file_path, "wb") as f:
        f.write(response.content)

    return file_path


# Keep old name as alias so extractor.py / other code still works
download_image = download_file


def send_message(chat_id, text):
    """Send a text reply back to the Telegram user."""

    if not chat_id:
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    requests.post(url, json={"chat_id": chat_id, "text": text})
