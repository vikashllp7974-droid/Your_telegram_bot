import os
import asyncio
import threading
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

MASTER_TOKEN = os.environ.get("MASTER_TOKEN")

web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "Auto Token & Auto-Reply Bot is Running!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port)

running_bots = {}
# हर क्लोन बॉट के लिए कस्टम ऑटो-रिप्लाई स्टोर करने के लिए
custom_replies = {}

# --- क्लोन बॉट के फीचर्स (जो यूजर के बॉट में चलेंगे) ---
async def clone_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "नमस्ते! मैं एक Auto-Reply बॉट हूँ।\n"
        "आप मुझसे कुछ भी पूछ सकते हैं या `/setreply आपका मैसेज` लिखकर मेरा ऑटो-रिप्लाई बदल सकते हैं।"
    )

async def set_custom_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot_token = context.bot.token
    new_reply = " ".join(context.args)
    
    if not new_reply:
        await update.message.reply_text("❌ कृपया कमांड के साथ मैसेज लिखें। उदाहरण:\n`/setreply अभी मैं व्यस्त हूँ, बाद में बात करेंगे।`")
        return
        
    custom_replies[bot_token] = new_reply
    await update.message.reply_text(f"✅ आपका नया Auto-Reply सेट हो गया है:\n\n\"{new_reply}\"")

async def clone_auto_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text.lower()
    bot_token = context.bot.token

    # अगर यूजर ने कोई कस्टम रिप्लाई सेट किया है, तो वही भेजें
    if bot_token in custom_replies:
        await update.message.reply_text(custom_replies[bot_token])
        return

    # डिफ़ॉल्ट स्मार्ट ऑटो-रिप्लाई
    if any(word in user_text for word in ["hi", "hello", "hey", "नमस्ते", "हेलो"]):
        reply = "नमस्ते! 👋 बताइए, मैं आपकी क्या मदद कर सकता हूँ?"
    elif any(word in user_text for word in ["kaise ho", "how are you", "कैसे हो"]):
        reply = "मैं बिल्कुल ठीक हूँ! 😊 आप कैसे हैं?"
    elif any(word in user_text for word in ["help", "मदद", "सहायता"]):
        reply = "मैं एक ऑटो-रिप्लाई बॉट हूँ। आप `/setreply` लिखकर मेरा जवाब बदल सकते हैं।"
    elif any(word in user_text for word in ["bye", "बाय"]):
        reply = "अलविदा! फिर मिलेंगे। 👋"
    else:
        reply = "धन्यवाद! आपका मैसेज मिल गया है, जल्द ही आपसे संपर्क किया जाएगा। 📩"

    await update.message.reply_text(reply)

async def start_clone_bot(token: str):
    if token in running_bots:
        return False
    
    clone_app = Application.builder().token(token).build()
    
    # क्लोन बॉट के कमांड्स और ऑटो-रिप्लाई हैंडलर जोड़ना
    clone_app.add_handler(CommandHandler("start", clone_start))
    clone_app.add_handler(CommandHandler("setreply", set_custom_reply))
    clone_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, clone_auto_reply))
    
    await clone_app.initialize()
    await clone_app.start()
    await clone_app.updater.start_polling()
    
    running_bots[token] = clone_app
    return True

# --- Master Bot के कमांड्स ---
async def master_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "स्वागत है! अपना **Auto-Reply बॉट** लाइव करने के लिए @BotFather से मिला **Bot Token** यहाँ पेस्ट करें:"
    )

async def handle_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    
    if ":" not in token or len(token) < 35:
        await update.message.reply_text("❌ यह सही Bot Token नहीं है। कृपया सही टोकन भेजें।")
        return

    msg = await update.message.reply_text("⏳ आपका Auto-Reply बॉट तैयार किया जा रहा है...")
    
    try:
        success = await start_clone_bot(token)
        if success:
            await msg.edit_text(
                "✅ आपका **Auto-Reply बॉट** लाइव हो गया है!\n"
                "अब अपने नए बॉट पर जाकर 'Hi' लिखें या `/setreply` से अपना कस्टम मैसेज सेट करें।"
            )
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
    
    print("Master Auto-Reply Bot चालू हो गया है...")
    await master_app.initialize()
    await master_app.start()
    await master_app.updater.start_polling()
    
    await asyncio.Event().wait()

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    asyncio.run(main())
