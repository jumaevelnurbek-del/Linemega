
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes
)

TOKEN = os.getenv("8798225764:AAFFBWwFw4G3iwt9A4SM8rx5WMfW55dNxA8")

users = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    if user_id not in users:
        users[user_id] = {"refs": 0}

    if context.args:
        try:
            ref_id = int(context.args[0])
            if ref_id != user_id and ref_id in users:
                users[ref_id]["refs"] += 1
        except ValueError:
            pass

    keyboard = [
        [InlineKeyboardButton("🎁 20 000 so'm sovg'a", callback_data="gift")],
        [InlineKeyboardButton("🔗 Shaxsiy taklif havolam", callback_data="link")],
        [InlineKeyboardButton("👥 Referal hisoblagich", callback_data="refs")]
    ]

    await update.message.reply_text(
        "Assalomu alaykum! Botimizga xush kelibsiz.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    if query.data == "gift":
        await query.message.reply_text(
            "🎁 20 000 so'mlik sovg'a haqida ma'lumot."
        )

    elif query.data == "link":
        me = await context.bot.get_me()
        link = f"https://t.me/{me.username}?start={user_id}"
        await query.message.reply_text(f"🔗 Shaxsiy havolangiz:\n{link}")

    elif query.data == "refs":
        count = users.get(user_id, {}).get("refs", 0)
        await query.message.reply_text(f"👥 Taklif qilganlaringiz: {count}")

def main():
    if not TOKEN:
        raise ValueError("BOT_TOKEN sozlanmagan!")

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.run_polling()

if __name__ == "__main__":
    main()

