
import os
import sqlite3
import logging
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ============== SOZLAMALAR ==============

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

DB_NAME = "linebet.db"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# ============== BAZA ==============

def db():
    return sqlite3.connect(DB_NAME)

def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            phone TEXT,
            joined TEXT
        )
    """)

    con.commit()
    con.close()

def save_user(user):
    con = db()
    cur = con.cursor()

    cur.execute("""
        INSERT OR IGNORE INTO users
        (user_id, username, full_name, joined)
        VALUES (?, ?, ?, ?)
    """, (
        user.id,
        user.username or "",
        user.full_name or "",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    cur.execute("""
        UPDATE users SET username=?, full_name=?
        WHERE user_id=?
    """, (
        user.username or "",
        user.full_name or "",
        user.id
    ))

    con.commit()
    con.close()

def save_phone(user_id, phone):
    con = db()
    cur = con.cursor()
    cur.execute(
        "UPDATE users SET phone=? WHERE user_id=?",
        (phone, user_id)
    )
    con.commit()
    con.close()

def get_users_count():
    con = db()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    count = cur.fetchone()[0]
    con.close()
    return count

# ============== MENYU ==============

def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["🎁 20 000 so'm sovg'a"],
            ["🔗 Shaxsiy taklif havolasi"],
            ["👥 Referallarim"],
            ["✉️ Adminga xabar"],
            ["📱 Telefon raqamni ulashish"],
        ],
        resize_keyboard=True
    )

def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👥 Obunachilar", callback_data="users")],
    ])

def header():
    return (
        "🟢 <b>LINEBET</b>\n"
        f"👥 Obunachilar: <b>{get_users_count()}</b>\n"
        "━━━━━━━━━━━━━━\n"
    )

# ============== START ==============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    save_user(user)

    context.user_data["waiting_message"] = False

    await update.message.reply_text(
        header() + "\n"
        "Xush kelibsiz!\n"
        "Kerakli bo'limni tanlang.",
        reply_markup=main_keyboard(),
        parse_mode="HTML"
    )

    if user.id == ADMIN_ID:
        await update.message.reply_text(
            "⚙️ Admin paneli",
            reply_markup=admin_keyboard()
        )

# ============== TELEFON ==============

async def phone_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton(
            "📱 Telefon raqamni ulashish",
            request_contact=True
        )]],
        resize_keyboard=True,
        one_time_keyboard=True
    )

    await update.message.reply_text(
        "Telefon raqamingizni ulashing:",
        reply_markup=keyboard
    )

async def contact_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    contact = update.message.contact
    user = update.effective_user

    if contact.user_id != user.id:
        await update.message.reply_text(
            "Iltimos, o'zingizning telefon raqamingizni ulashing."
        )
        return

    save_phone(user.id, contact.phone_number)

    await update.message.reply_text(
        "✅ Telefon raqamingiz saqlandi.",
        reply_markup=main_keyboard()
    )

    if ADMIN_ID:
        await context.bot.send_message(
            ADMIN_ID,
            "📱 Yangi telefon raqami\n"
            f"Ism: {user.full_name}\n"
            f"ID: {user.id}\n"
            f"Telefon: {contact.phone_number}"
        )

# ============== OBUNACHIDAN AD MINGA ==============

async def user_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.message
    save_user(user)

    if context.user_data.get("waiting_message"):
        context.user_data["waiting_message"] = False

        if not ADMIN_ID:
            await message.reply_text("Admin sozlanmagan.")
            return

        try:
            await context.bot.send_message(
                ADMIN_ID,
                "📩 YANGI XABAR\n\n"
                f"👤 Ism: {user.full_name}\n"
                f"🆔 ID: {user.id}\n"
                f"🔗 Username: @{user.username or 'yo‘q'}\n\n"
                f"💬 Xabar:\n{message.text or '[Matn bo‘lmagan xabar]'}",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        "↩️ Javob berish",
                        callback_data=f"reply_{user.id}"
                    )
                ]])
            )

            await message.reply_text("✅ Xabaringiz adminga yuborildi.")

        except Exception:
            logging.exception("Admin xabarini yuborishda xato")
            await message.reply_text("Xabar yuborilmadi. Keyinroq urinib ko‘ring.")

        return

    text = message.text or ""

    if text == "✉️ Adminga xabar":
        context.user_data["waiting_message"] = True
        await message.reply_text("✍️ Adminga yubormoqchi bo'lgan xabaringizni yozing.")
    elif text == "📱 Telefon raqamni ulashish":
        await phone_request(update, context)
    elif text == "👥 Referallarim":
        await message.reply_text("Referal hisoblagichi keyingi referal modulida ulanadi.")
    elif text == "🔗 Shaxsiy taklif havolasi":
        await message.reply_text("Shaxsiy taklif havolasi referal modulida ulanadi.")
    elif text == "🎁 20 000 so'm sovg'a":
        await message.reply_text("🎁 Sovg'a bo'limi.")
    else:
        await message.reply_text("Menyudan kerakli bo'limni tanlang.")

# ============== ADMIN JAVOBI ==============

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    data = query.data

    if data == "users":
        await query.message.reply_text(
            f"👥 Jami obunachilar: {get_users_count()}"
        )

    elif data.startswith("reply_"):
        target_id = int(data.split("_")[1])
        context.user_data["reply_to_user"] = target_id

        await query.message.reply_text(
            f"✍️ {target_id} foydalanuvchiga yuboriladigan javobni yozing."
        )

async def admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if user.id != ADMIN_ID:
        return

    target_id = context.user_data.get("reply_to_user")

    if not target_id:
        return

    try:
        await context.bot.copy_message(
            chat_id=target_id,
            from_chat_id=update.effective_chat.id,
            message_id=update.message.message_id
        )

        await update.message.reply_text("✅ Xabar foydalanuvchiga yuborildi.")

    except Exception:
        logging.exception("Admin javobini yuborishda xato")
        await update.message.reply_text(
            "❌ Xabar yuborilmadi. Foydalanuvchi botni bloklagan bo'lishi mumkin."
        )

    context.user_data.pop("reply_to_user", None)

# ============== ISHGA TUSHIRISH ==============

def main():
    if not BOT_TOKEN or not ADMIN_ID:
        raise ValueError("BOT_TOKEN yoki ADMIN_ID sozlanmagan!")

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(admin_callback))
    app.add_handler(MessageHandler(filters.CONTACT, contact_handler))

    app.add_handler(
        MessageHandler(
            filters.ALL & ~filters.COMMAND,
            user_message,
            block=False
        )
    )

    app.add_handler(
        MessageHandler(
            filters.ALL & ~filters.COMMAND,
            admin_reply,
            block=False
        ),
        group=1
    )

    print("LINEBET bot ishga tushdi!")
    app.run_polling()

if __name__ == "__main__":
    main()
