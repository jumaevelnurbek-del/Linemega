
import os
import sqlite3
import logging
import asyncio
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
        UPDATE users
        SET username=?, full_name=?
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

def get_users():
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT user_id FROM users WHERE user_id != ?",
        (ADMIN_ID,)
    )
    users = [row[0] for row in cur.fetchall()]
    con.close()
    return users

def get_users_count():
    return len(get_users())

# ============== DIZAYN VA MENYU ==============

def main_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["🎁 20 000 so'm sovg'a"],
            ["🔗 Shaxsiy taklif havolasi"],
            ["👥 Referallarim"],
            ["✉️ Adminga xabar"],
            [KeyboardButton(
                "📱 Telefon raqamni ulashish",
                request_contact=True
            )],
        ],
        resize_keyboard=True
    )

def admin_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📢 Barchaga xabar yuborish",
                callback_data="broadcast"
            )
        ],
        [
            InlineKeyboardButton(
                "👥 Obunachilar soni",
                callback_data="users"
            )
        ],
        [
            InlineKeyboardButton(
                "❌ Bekor qilish",
                callback_data="cancel"
            )
        ]
    ])

def header():
    return (
        "🟢 <b>LINEBET</b>\n"
        f"👥 Obunachilar: <b>{get_users_count()}</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
    )

# ============== START ==============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if user.id != ADMIN_ID:
        save_user(user)

    context.user_data.clear()

    await update.message.reply_text(
        header() + "\n"
        "Assalomu alaykum!\n"
        "LINEBET botiga xush kelibsiz.\n\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=main_keyboard(),
        parse_mode="HTML"
    )

    if user.id == ADMIN_ID:
        await update.message.reply_text(
            "⚙️ ADMIN PANELI",
            reply_markup=admin_keyboard()
        )

# ============== ADMIN PANELI ==============

async def admin_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    user = query.from_user

    if user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    await query.answer()

    if query.data == "users":
        await query.message.reply_text(
            f"👥 Jami obunachilar: {get_users_count()}"
        )

    elif query.data == "broadcast":
        context.user_data.clear()
        context.user_data["waiting_broadcast"] = True

        await query.message.reply_text(
            "📢 BARCHAGA XABAR YUBORISH\n\n"
            "Endi yubormoqchi bo'lgan xabaringizni jo'nating.\n"
            "Matn, rasm, video yoki boshqa xabar yuborishingiz mumkin.\n\n"
            "Bekor qilish uchun /cancel buyrug'ini yuboring."
        )

    elif query.data == "cancel":
        context.user_data.clear()
        await query.message.reply_text("❌ Amal bekor qilindi.")

# ============== BEKOR QILISH ==============

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("❌ Amal bekor qilindi.")

# ============== TELEFON RAQAMI ==============

async def contact_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    contact = update.message.contact

    if contact.user_id != user.id:
        await update.message.reply_text(
            "Iltimos, o'zingizning telefon raqamingizni ulashing."
        )
        return

    save_user(user)
    save_phone(user.id, contact.phone_number)

    await update.message.reply_text(
        "✅ Telefon raqamingiz saqlandi.",
        reply_markup=main_keyboard()
    )

    if ADMIN_ID:
        await context.bot.send_message(
            ADMIN_ID,
            "📱 YANGI TELEFON RAQAMI\n\n"
            f"Ism: {user.full_name}\n"
            f"ID: {user.id}\n"
            f"Username: @{user.username or 'yo‘q'}\n"
            f"Telefon: {contact.phone_number}"
        )

# ============== OBUNACHIDAN AD MINGA ==============

async def send_to_admin(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    message = update.message

    if not ADMIN_ID:
        await message.reply_text("Admin sozlanmagan.")
        return

    try:
        await context.bot.send_message(
            ADMIN_ID,
            "📩 YANGI OBUNACHI XABARI\n\n"
            f"👤 Ism: {user.full_name}\n"
            f"🆔 ID: {user.id}\n"
            f"🔗 Username: @{user.username or 'yo‘q'}"
        )

        await context.bot.copy_message(
            chat_id=ADMIN_ID,
            from_chat_id=message.chat_id,
            message_id=message.message_id,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "↩️ Javob berish",
                    callback_data=f"reply_{user.id}"
                )
            ]])
        )

        await message.reply_text(
            "✅ Xabaringiz adminga yuborildi."
        )

    except Exception:
        logging.exception("Adminga xabar yuborilmadi")
        await message.reply_text(
            "❌ Xabar yuborilmadi. Keyinroq urinib ko'ring."
        )

# ============== ADMINDAN BARCHAGA ==============

async def broadcast_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.message
    users = get_users()

    if not users:
        await message.reply_text(
            "Hozircha obunachilar mavjud emas."
        )
        return

    sent = 0
    failed = 0

    status = await message.reply_text(
        "📢 Xabar yuborilmoqda..."
    )

    for user_id in users:
        try:
            await context.bot.copy_message(
                chat_id=user_id,
                from_chat_id=message.chat_id,
                message_id=message.message_id
            )
            sent += 1
            await asyncio.sleep(0.04)

        except Exception as error:
            failed += 1
            logging.warning(
                "Xabar %s ga yuborilmadi: %s",
                user_id,
                error
            )

    await status.edit_text(
        "✅ XABAR TARQATISH YAKUNLANDI\n\n"
        f"👥 Jami obunachilar: {len(users)}\n"
        f"✅ Yetkazildi: {sent}\n"
        f"❌ Yetkazilmadi: {failed}"
    )

# ============== ADMIN JAVOBI ==============

async def send_admin_reply(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.message
    target_id = context.user_data.get("reply_to_user")

    if not target_id:
        return False

    try:
        await context.bot.copy_message(
            chat_id=target_id,
            from_chat_id=message.chat_id,
            message_id=message.message_id
        )

        await message.reply_text(
            "✅ Javob obunachiga yuborildi."
        )

    except Exception:
        logging.exception("Admin javobi yuborilmadi")
        await message.reply_text(
            "❌ Xabar yuborilmadi. Foydalanuvchi botni bloklagan bo'lishi mumkin."
        )

    context.user_data.pop("reply_to_user", None)
    return True

# ============== ASOSIY XABAR HANDLER ==============

async def message_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    message = update.message

    if not message:
        return

    # ADMIN XABARLARI
    if user.id == ADMIN_ID:

        if context.user_data.get("waiting_broadcast"):
            context.user_data["waiting_broadcast"] = False
            await broadcast_message(update, context)
            return

        if context.user_data.get("reply_to_user"):
            await send_admin_reply(update, context)
            return

        await message.reply_text(
            "⚙️ Admin panelidan kerakli amalni tanlang.",
            reply_markup=admin_keyboard()
        )
        return

    # OBUNACHI XABARLARI
    save_user(user)

    text = message.text or ""

    if context.user_data.get("waiting_message"):
        context.user_data["waiting_message"] = False
        await send_to_admin(update, context)
        return

    if text == "✉️ Adminga xabar":
        context.user_data["waiting_message"] = True

        await message.reply_text(
            "✍️ Adminga yubormoqchi bo'lgan xabaringizni yozing."
        )
        return

    elif text == "👥 Referallarim":
        await message.reply_text(
            "👥 Referal hisoblagichi."
        )
        return

    elif text == "🔗 Shaxsiy taklif havolasi":
        await message.reply_text(
            "🔗 Shaxsiy taklif havolasi bo'limi."
        )
        return

    elif text == "🎁 20 000 so'm sovg'a":
        await message.reply_text(
            "🎁 Sovg'a bo'limi."
        )
        return

    elif text == "📱 Telefon raqamni ulashish":
        await message.reply_text(
            "Telefon raqamini ulashish uchun quyidagi tugmani bosing.",
            reply_markup=ReplyKeyboardMarkup(
                [[KeyboardButton(
                    "📱 Telefon raqamni ulashish",
                    request_contact=True
                )]],
                resize_keyboard=True
            )
        )
        return

    await message.reply_text(
        "Menyudan kerakli bo'limni tanlang.",
        reply_markup=main_keyboard()
    )

# ============== ADMIN JAVOB TUGMASI ==============

async def reply_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query

    if query.from_user.id != ADMIN_ID:
        await query.answer("Ruxsat yo'q!", show_alert=True)
        return

    data = query.data

    if data.startswith("reply_"):
        await query.answer()

        target_id = int(data.split("_", 1)[1])

        context.user_data.clear()
        context.user_data["reply_to_user"] = target_id

        await query.message.reply_text(
            f"✍️ {target_id} foydalanuvchiga javob yozing.\n"
            "Bekor qilish uchun /cancel yuboring."
        )

# ============== ISHGA TUSHIRISH ==============

def main():
    if not BOT_TOKEN or not ADMIN_ID:
        raise ValueError(
            "BOT_TOKEN yoki ADMIN_ID sozlanmagan!"
        )

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))

    app.add_handler(
        CallbackQueryHandler(
            reply_callback,
            pattern=r"^reply_"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            admin_callback,
            pattern=r"^(users|broadcast|cancel)$"
        )
    )

    app.add_handler(
        MessageHandler(
            filters.CONTACT,
            contact_handler
        )
    )

    app.add_handler(
        MessageHandler(
            filters.ALL & ~filters.COMMAND,
            message_handler
        )
    )

    print("LINEBET BOT ISHGA TUSHDI!")

    app.run_polling()


if __name__ == "__main__":
    main()
