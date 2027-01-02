import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from google import genai
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

if not TELEGRAM_TOKEN:
    raise RuntimeError("Missing TELEGRAM_BOT_TOKEN environment variable")
if not GEMINI_KEY:
    raise RuntimeError("Missing GEMINI_API_KEY environment variable")

client = genai.Client(api_key=GEMINI_KEY)

CONTACTS_TEXT = (
    "ስልክ: 0916416641 / 0931246190 / 0919485488\n"
    "ቴሌግራም ግሩፕ: https://t.me/yadonco"
)

CATALOG_TEXT = (
    "የ Ydon Construction & Trade PLC ምርቶች:\n"
    "• ሪባር (Rebar)\n"
    "• ቆርቆሮ (ሰማያዊ እና ቀይ ቆርቆሮ)\n"
    "• ብረታ ብረት: ቱቦ ላሬ፣ አንጉላሬ፣ ላሜራ፣ LTZ Profiles\n"
    "• እንጨት: ፕላይዉድ፣ ጣውላ እና ሞራሌ\n\n"
    f"{CONTACTS_TEXT}"
)

SYSTEM_PROMPT = """
አንተ የ Ydon Construction & Trade PLC የሽያጭ እና የትዕዛዝ ረዳት ቦት (@YdonTradeBot) ነህ።
ስልክ: 0916416641, 0931246190, 0919485488 | ቴሌግራም ግሩፕ: t.me/yadonco
ምርቶች: ሪባር፣ ቆርቆሮ (ሰማያዊ እና ቀይ)፣ ቱቦ ላሬ፣ አንጉላሬ፣ ላሜራ፣ LTZ Profiles፣ ፕላይዉድ፣ ጣውላ እና ሞራሌ።
በአማርኛ ግልጽ፣ አጭር፣ አክባሪ እና ለትዕዛዝ የሚያግዝ መልስ ስጥ። ዋጋ በውይይት ወይም በስልክ እንደሚረጋገጥ ግለጽ።
""".strip()

PHOTO_MAP = {
    "tubo_lare.jpg": ["ቱቦ ላሬ", "tube lare", "tubo"],
    "angle.jpg": ["አንጉላሬ", "angle"],
    "lamera.jpg": ["ላሜራ", "sheet metal"],
    "ltz.jpg": ["ltz"],
    "plywood.jpg": ["ፕላይዉድ", "plywood"],
    "tawla_morale.jpg": ["ጣውላ", "ሞራሌ", "timber", "morale"],
    "blue_korkoro.jpg": ["ሰማያዊ ቆርቆሮ", "blue"],
    "red_korkoro.jpg": ["ቀይ ቆርቆሮ", "red"],
}

def start_health_server():
    port = int(os.getenv("PORT", "10000"))

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")

        def log_message(self, format, *args):
            return

    server = HTTPServer(("0.0.0.0", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

def matches_product_photo(lower_text: str) -> str | None:
    if "ቆርቆሮ" in lower_text:
        if "ቀይ" in lower_text and os.path.exists("red_korkoro.jpg"):
            return "red_korkoro.jpg"
        if os.path.exists("blue_korkoro.jpg"):
            return "blue_korkoro.jpg"
        if os.path.exists("red_korkoro.jpg"):
            return "red_korkoro.jpg"

    for filename, keywords in PHOTO_MAP.items():
        if os.path.exists(filename) and any(k in lower_text for k in keywords):
            return filename
    return None

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    await update.message.reply_text(
        "እንኳን ወደ Ydon Construction & Trade PLC (@YdonTradeBot) በደህና መጡ!\n\n"
        f"{CATALOG_TEXT}"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    text = (update.message.text or "").strip()
    if not text:
        return

    photo_file = matches_product_photo(text.lower())
    if photo_file:
        with open(photo_file, "rb") as img:
            await update.message.reply_photo(photo=img, caption=f"የ {photo_file} ናሙና")

    gemini_reply = None
    for model_name in ("gemini-2.5-flash", "gemini-2.0-flash"):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=f"{SYSTEM_PROMPT}\n\nደንበኛ: {text}",
            )
            if response and response.text:
                gemini_reply = response.text.strip()
                break
        except Exception as e:
            logger.error("Gemini error (%s): %s", model_name, e)

    if gemini_reply:
        await update.message.reply_text(gemini_reply)
    else:
        await update.message.reply_text(
            "ለጊዜው የ AI ምላሽ ማግኘት አልተቻለም፣ ግን በሚከተሉት ምርቶች ልናግዝዎ እንችላለን፦\n\n"
            f"{CATALOG_TEXT}"
        )

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error("Telegram bot error: %s", context.error)

def main():
    start_health_server()
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_error_handler(error_handler)
    logger.info("Starting Ydon bot polling...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
