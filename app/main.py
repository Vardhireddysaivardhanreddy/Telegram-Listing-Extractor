from fastapi import FastAPI, Request

from app.telegram_handler import process_telegram_update

app = FastAPI()


@app.get("/")
def home():
    return {"message": "Bot Running"}


@app.post("/webhook")
async def telegram_webhook(request: Request):
    try:
        data = await request.json()
        process_telegram_update(data)
    except Exception as e:
        # Log but always return 200 so Telegram doesn't retry endlessly
        print(f"[Webhook] ❌ Failed to parse update: {e}")

    return {"status": "ok"}
