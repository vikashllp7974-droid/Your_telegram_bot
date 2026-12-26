import os
import asyncio
import threading
from flask import Flask, request, jsonify
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

MASTER_TOKEN = os.environ.get("MASTER_TOKEN")
# Render का URL अपने आप लेने के लिए
RENDER_URL = os.environ.get("RENDER_EXTERNAL_URL", "https://onrender.com")

web_app = Flask(__name__)

# डेटा स्टोर करने के लिए
running_bots = {}
custom_replies = {}
user_channels = {}  # यूजर के Channel ID सेव करने के लिए
main_loop = None
master_bot_instance = None

# --- 1. Web Server & Webhook Alert Receiver ---
@web_app.route('/')
def home():
    return "Auto Token, Auto-Reply & Alert Forwarder Bot is Running!"

# यह लिंक किसी भी वेबसाइट/ऐप/फॉर्म से डेटा लेकर सीधे Telegram चैनल पर भेजेगा
@web_app.route('/alert/<user_id>', methods=['POST', 'GET'])
def receive_alert(user_id):
    channel_id = user_channels.get(str(user_id))
    if not channel_id:
        return jsonify({"status": "error", "message": "Channel ID not configured for this user"}), 404

    # JSON डेटा या URL पैरामीटर से मैसेज निकालना
    data = request.get_json(silent=True) or request.args.to_dict()
    if not data:
        return jsonify({"status": "error", "message": "No data received"}), 400

    # मैसेज को सुंदर फॉर्मेट में तैयार करना
    formatted_msg = "🔔 **नया अलर्ट / डेटा प्राप्त हुआ:**\n\n"
    for key, value in data.items():
        formatted_msg += f"• **{key}:** `{value}`\n"

    # बैकग्राउंड में Telegram चैनल पर मैसेज भेजना
    if main_loop and master_bot_instance:
        asyncio.run_coroutine_threadsafe(
            master_bot_instance.bot.send_message(
                chat_id=channel_id, text=formatted_msg, parse_mode="Markdown"
            ),
            main_loop
        )
        return jsonify({"status": "success", "message": "Alert forwarded to Telegram!"}), 200

    return jsonify({"status": "error", "message": "Bot not ready"}), 500

def run_web():
    port = int(os.environ.get("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port)

# --- 2. क्लोन बॉट के फीचर्स (Auto-Reply) ---
async def clone_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "नमस्ते! मैं एक Auto-Reply बॉट हूँ।\n"
        "`/setreply आपका मैसेज` लिखकर मेरा ऑटो-रिप्लाई बदलें।"
    )

async def set_custom_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    bot_token = context.bot.token
    new_reply = " ".join(context.args)
    if not new_reply:
        await update.message.reply_text("❌ उदाहरण:\n`/setreply अभी मैं व्यस्त हूँ, बाद में बात करेंगे।`")
        return
    custom_replies[bot_token] = new_reply
    await update.message.reply_text(f"✅ नया Auto-Reply सेट हो गया:\n\"{new_reply}\"")

async def clone_auto_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text.lower()
    bot_token = context.bot.token

    if bot_token in custom_replies:
        await update.message.reply_text(custom_replies[bot_token])
        return

    if any(word in user_text for word in ["hi", "hello", "hey", "नमस्ते", "हेलो"]):
        reply = "नमस्ते! 👋 बताइए, मैं आपकी क्या मदद कर सकता हूँ?"
    elif any(word in user_text for word in ["kaise ho", "how are you", "कैसे हो"]):
        reply = "मैं बिल्कुल ठीक हूँ! 😊 आप कैसे हैं?"
    else:
        reply = "धन्यवाद! आपका मैसेज मिल गया है, जल्द ही संपर्क किया जाएगा। 📩"

    await update.message.reply_text(reply)

async def start_clone_bot(token: str):
    if token in running_bots:
        return False
    clone_app = Application.builder().token(token).build()
    clone_app.add_handler(CommandHandler("start", clone_start))
    clone_app.add_handler(CommandHandler("setreply", set_custom_reply))
    clone_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, clone_auto_reply))
    await clone_app.initialize()
    await clone_app.start()
    await clone_app.updater.start_polling()
    running_bots[token] = clone_app
    return True

# --- 3. Master Bot के कमांड्स ---
async def master_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "स्वागत है! यहाँ आप 2 काम कर सकते हैं:\n\n"
        "1️⃣ **नया Auto-Reply बॉट बनाएं:** @BotFather से मिला अपना **Bot Token** यहाँ भेजें।\n"
        "2️⃣ **वेबसाइट/ऐप अलर्ट चैनल पर पाएं:** `/setchannel -100xxxxxxxxxx` लिखकर अपना चैनल सेट करें।"
    )

async def set_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    if not context.args:
        await update.message.reply_text(
            "❌ कृपया कमांड के साथ अपना Channel ID लिखें। उदाहरण:\n"
            "`/setchannel -1001234567890`\n\n"
            "*(ध्यान रखें: इस बॉट को अपने चैनल में Admin ज़रूर बनाएं)*",
            parse_mode="Markdown"
        )
        return

    channel_id = context.args[0].strip()
    if not (channel_id.startswith("-100") and channel_id[1:].isdigit()):
        await update.message.reply_text("❌ गलत Channel ID! ID हमेशा `-100` से शुरू होनी चाहिए।")
        return

    user_channels[user_id] = channel_id
    webhook_link = f"{RENDER_URL}/alert/{user_id}?Event=Test&Status=Working"

    await update.message.reply_text(
        f"✅ आपका चैनल (`{channel_id}`) जुड़ गया है!\n\n"
        f"🔗 **आपका अलर्ट लिंक (Webhook URL):**\n`{webhook_link}`\n\n"
        "अब आप इस लिंक पर क्लिक करके या अपनी वेबसाइट/ऐप से इस पर डेटा भेजकर सीधे अपने चैनल पर लाइव अलर्ट पा सकते हैं!",
        parse_mode="Markdown"
    )

async def handle_token(update: Update, context: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    if ":" not in token or len(token) < 35:
        await update.message.reply_text("❌ यह सही Bot Token नहीं है। नया बॉट बनाने के लिए सही टोकन भेजें या `/start` दबाएं।")
        return

    msg = await update.message.reply_text("⏳ आपका बॉट लाइव किया जा रहा है...")
    try:
        success = await start_clone_bot(token)
        if success:
            await msg.edit_text("✅ आपका **Auto-Reply बॉट** लाइव हो गया है! अपने नए बॉट पर जाकर `/start` दबाएं।")
        else:
            await msg.edit_text("⚠️ यह बॉट पहले से ही चालू है।")
    except Exception as e:
        await msg.edit_text(f"❌ टोकन गलत है या एरर आया:\n`{e}`")

async def main():
    global main_loop, master_bot_instance
    if not MASTER_TOKEN:
        print("Error: MASTER_TOKEN नहीं मिला!")
        return

    main_loop = asyncio.get_running_loop()
    master_app = Application.builder().token(MASTER_TOKEN).build()
    master_bot_instance = master_app

    master_app.add_handler(CommandHandler("start", master_start))
    master_app.add_handler(CommandHandler("setchannel", set_channel))
    master_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_token))

    print("Master Bot चालू हो गया है...")
    await master_app.initialize()
    await master_app.start()
    await master_app.updater.start_polling()
    await asyncio.Event().wait()

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    asyncio.run(main())
