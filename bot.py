import os
import time
import threading
import requests
from flask import Flask
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

# Render से BOT_TOKEN लेना (8880196675:AAEP5_xwuGu4TYbkS0FmK6zOLMJZ2UOcssg
BOT_TOKEN = os.environ.get("BOT_TOKEN", "आपका_BOT_TOKEN_यहाँ_डालें")

# स्टेप्स के नाम
FB_URL, FB_NICK, CH_ID, CH_NICK, DEV_ID = range(5)

# यूज़र डेटा सेव करने के लिए
user_configs = {}

# --- Flask Server (Render पर 24/7 लाइव रखने के लिए) ---
app = Flask(__name__)

@app.route('/')
def home():
    return "Auto Token Bot is Running!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

# --- Firebase Monitoring Function ---
def monitor_firebase(chat_id, bot_token):
    config = user_configs.get(chat_id)
    if not config:
        return
    
    url = config['fb_url'].rstrip('/') + f"/{config['dev_id']}.json"
    last_data = None
    send_url = f"https://telegram.org{bot_token}/sendMessage"
    
    while chat_id in user_configs:
        try:
            res = requests.get(url, timeout=10).json()
            if res and res != last_data:
                last_data = res
                msg_text = (
                    f"🔔 **New Update ({config['fb_nick']})**\n"
                    f"📱 **Device:** `{config['dev_id']}`\n\n"
                    f"`{res}`"
                )
                requests.post(send_url, json={
                    "chat_id": config['ch_id'],
                    "text": msg_text,
                    "parse_mode": "Markdown"
                })
        except Exception as e:
            print("Firebase Error:", e)
        time.sleep(5)

# --- Bot Conversation Steps ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔗 Send Firebase URL:")
    return FB_URL

async def get_fb_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['fb_url'] = update.message.text.strip()
    await update.message.reply_text("📝 Send a Nickname for this Firebase:")
    return FB_NICK

async def get_fb_nick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['fb_nick'] = update.message.text.strip()
    await update.message.reply_text("🆔 Send Channel ID (e.g., -100...):")
    return CH_ID

async def get_ch_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ch_id = update.message.text.strip()
    if not (ch_id.startswith("-100") or ch_id.lstrip("-").isdigit()):
        await update.message.reply_text("❌ Invalid ID. Send Channel ID (e.g., -100...):")
        return CH_ID
    
    context.user_data['ch_id'] = ch_id
    await update.message.reply_text("📝 Send a Nickname for this Channel:")
    return CH_NICK

async def get_ch_nick(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['ch_nick'] = update.message.text.strip()
    await update.message.reply_text("❌ No devices found. Send Device ID manually:")
    return DEV_ID

async def get_dev_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    dev_id = update.message.text.strip()
    
    user_configs[chat_id] = {
        'fb_url': context.user_data['fb_url'],
        'fb_nick': context.user_data['fb_nick'],
        'ch_id': context.user_data['ch_id'],
        'ch_nick': context.user_data['ch_nick'],
        'dev_id': dev_id
    }
    
    await update.message.reply_text(
        f"✅ **Setup Complete!**\n"
        f"Firebase: {context.user_data['fb_nick']}\n"
        f"Channel: {context.user_data['ch_nick']}\n"
        f"Device ID: `{dev_id}`\n\n"
        f"Monitoring started...",
        parse_mode="Markdown"
    )
    
    # बैकग्राउंड में मॉनिटरिंग शुरू करें
    threading.Thread(target=monitor_firebase, args=(chat_id, BOT_TOKEN), daemon=True).start()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Setup cancelled.")
    return ConversationHandler.END

def main():
    # Flask को अलग थ्रेड में चलाएं
    threading.Thread(target=run_flask, daemon=True).start()
    
    application = Application.builder().token(BOT_TOKEN).build()
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            FB_URL: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_fb_url)],
            FB_NICK: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_fb_nick)],
            CH_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_ch_id)],
            CH_NICK: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_ch_nick)],
            DEV_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_dev_id)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    
    application.add_handler(conv_handler)
    application.run_polling()

if __name__ == "__main__":
    main()
