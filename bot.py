import os
import asyncio
import threading
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Render के Environment Variable से Master Token लेगा
MASTER_TOKEN = os.environ.get("MASTER_TOKEN")

# Render के पोर्ट चेक को पास करने के लिए छोटा वेब सर्वर
web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Auto Token Bot is Running!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port)

# चालू क्लोन बॉट्स की लिस्ट
running_bots = {}

# --- क्लोन बॉट का फंक्शन (जो यूजर के बॉट में चलेगा) ---
async def clone_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("नमस्ते! यह बॉट Auto Token सिस्टम से लाइव हुआ है।")

async def start_clone_bot(token: str):
    if token in running_bots:
        return False
    
    clone_app = Application.builder().token(token).build()
    clone_app.add_handler(CommandHandler("start", clone_start))
    
    await clone_app.initialize()
    await clone_app.start()
    await clone_app.updater.start_polling()
    
    running_bots[token] = clone_app
    return True

# --- Master Bot के कमांड्स ---
async def master_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "स्वागत है! अपना नया बॉट बनाने के लिए @BotFather से मिला **Bot Token** यहाँ पेस्ट करें:"
    )

async def handle_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    
    if ":" not in token or len(token) < 35:
        await update.message.reply_text("❌ यह सही Bot Token नहीं है। कृपया सही टोकन भेजें।")
        return

    msg = await update.message.reply_text("⏳ टोकन चेक किया जा रहा है...")
    
    try:
        success = await start_clone_bot(token)
        if success:
            await msg.edit_text("✅ आपका बॉट लाइव हो गया है! अपने नए बॉट पर जाकर `/start` दबाएं।")
        else:
            await msg.edit_text("⚠️ यह बॉट पहले से ही चालू है।")
    except Exception as e:
        await msg.edit_text(f"❌ टोकन गलत है या कोई एरर आया:\n`{e}`")

async def main():
    if not MASTER_TOKEN:
        print("Error: MASTER_TOKEN नहीं मिला!")
        return

    master_app = Application.builder().token(MASTER_TOKEN).build()
    master_app.add_handler(CommandHandler("start", master_start))
    master_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_token))
    
    print("Master Bot चालू हो गया है...")
    await master_app.initialize()
    await master_app.start()
    await master_app.updater.start_polling()
    
    await asyncio.Event().wait()

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    asyncio.run(main())
