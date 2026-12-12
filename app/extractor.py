import google.generativeai as genai
import json

from app.config import GEMINI_API_KEY
from app.prompts import PROMPT

genai.configure(api_key=GEMINI_API_KEY)

model = genai.GenerativeModel("gemini-2.5-flash")


def extract_details(image_path):
    """
    Extracts listing(s) from an image.
    Always returns a LIST of dicts.
    Raises an exception on failure — caller handles it.
    """

    with open(image_path, "rb") as img:
        image_data = img.read()

    response = model.generate_content(
        [
            PROMPT,
            {
                "mime_type": "image/jpeg",
                "data": image_data
            }
        ],
        generation_config={
            "response_mime_type": "application/json"
        }
    )

    result = json.loads(response.text)

    if isinstance(result, dict):
        return [result]
    return result
