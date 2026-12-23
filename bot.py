
import os
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

db = sqlite3.connect("users.db", check_same_thread=False)

db.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    invited_by INTEGER DEFAULT NULL
)
""")
db.commit()


def get_stats():
    users = db.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    refs = db.execute(
        "SELECT COUNT(*) FROM users WHERE invited_by IS NOT NULL"
    ).fetchone()[0]

    return users, refs


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    exists = db.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    if not exists:
        referrer = None

        if context.args:
            try:
                ref = int(context.args[0])

                if ref != user_id:
                    found = db.execute(
                        "SELECT user_id FROM users WHERE user_id = ?",
                        (ref,)
                    ).fetchone()

                    if found:
                        referrer = ref

            except ValueError:
                pass

        db.execute(
            "INSERT INTO users (user_id, invited_by) VALUES (?, ?)",
            (user_id, referrer)
        )
        db.commit()

        # Har 5 ta yangi referalda adminga xabar
        if referrer is not None:
            count = db.execute(
                "SELECT COUNT(*) FROM users WHERE invited_by = ?",
                (referrer,)
            ).fetchone()[0]

            if count > 0 and count % 5 == 0:
                try:
                    await context.bot.send_message(
                        chat_id=ADMIN_ID,
                        text=(
                            "💚 LINEMEGA | REFERAL XABARNOMA\n\n"
                            "🎉 Yangi natija!\n\n"
                            f"👤 Foydalanuvchi ID: {referrer}\n"
                            f"🔗 Referallar soni: {count} ta"
                        )
                    )
                except Exception as e:
                    print("Admin xabari yuborilmadi:", e)

    bot = await context.bot.get_me()
    link = f"https://t.me/{bot.username}?start={user_id}"

    keyboard = [
        [InlineKeyboardButton(
            "🟢 🔗 SHAXSIY HAVOLAM",
            callback_data="link"
        )],
        [InlineKeyboardButton(
            "🟢 👥 REFERALLARIM",
            callback_data="refs"
        )],
        [InlineKeyboardButton(
            "💚 🎁 20 000 SO'M SOVG'A",
            callback_data="gift"
        )]
    ]

    if user_id == ADMIN_ID:
        keyboard.append([
            InlineKeyboardButton(
                "👑 ADMIN PANEL",
                callback_data="admin"
            )
        ])

    await update.message.reply_text(
        "🟢 LINEMEGA PREMIUM\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "💚 Assalomu alaykum!\n"
        "👑 LINEMEGA botiga xush kelibsiz!\n\n"
        "🔗 Shaxsiy havolangizni oling.\n"
        "👥 Do'stlaringizni taklif qiling.\n"
        "🎁 Sovg'a imkoniyatlaridan foydalaning.\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🟢 PREMIUM REFERRAL SYSTEM",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id

    if query.data == "link":
        bot = await context.bot.get_me()
        link = f"https://t.me/{bot.username}?start={user_id}"

        await query.message.reply_text(
            "💚 SIZNING SHAXSIY HAVOLANGIZ\n\n"
            f"{link}\n\n"
            "🔗 Havolani do'stlaringizga yuboring!"
        )

    elif query.data == "refs":
        count = db.execute(
            "SELECT COUNT(*) FROM users WHERE invited_by = ?",
            (user_id,)
        ).fetchone()[0]

        await query.message.reply_text(
            "🟢 REFERAL STATISTIKASI\n\n"
            f"👥 Sizning referallaringiz: {count} ta\n"
            f"🎯 Keyingi xabarnomagacha: {5 - count % 5} ta"
        )

    elif query.data == "gift":
        await query.message.reply_text(
            "🎁 20 000 SO'M SOVG'A\n\n"
            "💚 Sovg'a shartlari va olish tartibi "
            "admin tomonidan tasdiqlanadi."
        )

    elif query.data == "admin":
        if user_id != ADMIN_ID:
            return

        users, refs = get_stats()

        await query.message.reply_text(
            "👑 LINEMEGA ADMIN PANEL\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            f"👥 Jami foydalanuvchilar: {users}\n"
            f"🔗 Jami referallar: {refs}\n\n"
            "📢 Xabar tarqatish:\n"
            "/broadcast xabaringiz\n\n"
            "━━━━━━━━━━━━━━━━━━\n"
            "💚 ADMIN CONTROL PANEL"
        )


async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return

    if not context.args:
        await update.message.reply_text(
            "Foydalanish:\n/broadcast Xabar matni"
        )
        return

    message = " ".join(context.args)

    users = db.execute(
        "SELECT user_id FROM users"
    ).fetchall()

    sent = 0

    for row in users:
        try:
            await context.bot.send_message(
                chat_id=row[0],
                text=message
            )
            sent += 1
        except Exception as e:
            print("Xabar yuborilmadi:", e)

    await update.message.reply_text(
        f"💚 Xabar yuborildi: {sent} ta foydalanuvchiga."
    )


def main():
    if not TOKEN or not ADMIN_ID:
        raise ValueError(
            "BOT_TOKEN yoki ADMIN_ID sozlanmagan!"
        )

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("broadcast", broadcast))
    app.add_handler(CallbackQueryHandler(buttons))

    print("LINEMEGA PREMIUM BOT ISHGA TUSHDI!")

    app.run_polling()


if __name__ == "__main__":
    main()
