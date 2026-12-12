PROMPT = """
This image may contain ONE or MULTIPLE business listings.

Extract ALL listings found and return them as a JSON array.

Each listing object must have these fields:
- shop_name
- owner_name
- phone_number
- shop_number
- location
- city
- state
- category

Rules:
- Return a JSON ARRAY even if there is only one listing (e.g. [{...}]).
- Detect city and state from address or heading if possible.
- If a listing has multiple phone numbers, put the first in phone_number and the second in shop_number.
- If a field is unavailable return null.
- Do NOT merge multiple listings into one.
- Return valid JSON only, no explanation.
"""
