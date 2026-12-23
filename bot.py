
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

TOKEN = os.getenv("BOT_TOKEN")

users = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    users.setdefault(user_id, {"refs": 0})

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
        "Assalomu alaykum! LINEMEGA botiga xush kelibsiz!",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    if query.data == "gift":
        await query.message.reply_text(
            "🎁 Sovg'a haqida ma'lumot tez orada e'lon qilinadi."
        )

    elif query.data == "link":
        me = await context.bot.get_me()
        link = f"https://t.me/{me.username}?start={user_id}"
        await query.message.reply_text(
            f"🔗 Shaxsiy taklif havolangiz:\n{link}"
        )

    elif query.data == "refs":
        count = users.get(user_id, {}).get("refs", 0)
        await query.message.reply_text(
            f"👥 Taklif qilganlaringiz: {count}"
        )

def main():
    if not TOKEN:
        raise ValueError("BOT_TOKEN sozlanmagan!")

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.run_polling()

if __name__ == "__main__":
    main()


