
import os
import sqlite3
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove
)

from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# =================================
# SOZLAMALAR
# =================================

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

DB_NAME = "users.db"
REFERRAL_TARGET = 5
REWARD = "20 000 so'm"

logging.basicConfig(level=logging.INFO)


# =================================
# DATABASE
# =================================

def connect():
    return sqlite3.connect(DB_NAME)


def init_db():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                referrer_id INTEGER,
                referrals INTEGER DEFAULT 0,
                reward_status TEXT DEFAULT 'locked',
                phone_number TEXT
            )
        """)

        columns = [
            row[1] for row in
            con.execute("PRAGMA table_info(users)").fetchall()
        ]

        if "phone_number" not in columns:
            con.execute(
                "ALTER TABLE users ADD COLUMN phone_number TEXT"
            )


def get_user(user_id):
    with connect() as con:
        return con.execute(
            "SELECT * FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()


def total_users():
    with connect() as con:
        return con.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]


# =================================
# TELEFON RAQAM TUGMASI
# =================================

def phone_keyboard():
    return ReplyKeyboardMarkup(
        [[
            KeyboardButton(
                "📱 TELEFON RAQAMNI ULASHISH",
                request_contact=True
            )
        ]],
        resize_keyboard=True,
        one_time_keyboard=True
    )


async def ask_phone(update):
    await update.message.reply_text(
        "🟢 LINEMEGA\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "📱 Botdan foydalanish uchun telefon raqamingizni ulashing.\n\n"
        "Raqamingiz faqat sizning roziligingiz bilan olinadi.\n\n"
        "👇 Quyidagi tugmani bosing:",
        reply_markup=phone_keyboard()
    )


# =================================
# ASOSIY MENYU
# =================================

def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🎁 20 000 SO'M SOVG'A",
                callback_data="gift"
            )
        ],
        [
            InlineKeyboardButton(
                "🔗 SHAXSIY TAKLIF HAVOLAM",
                callback_data="link"
            )
        ],
        [
            InlineKeyboardButton(
                "👥 REFERALLARIM",
                callback_data="stats"
            )
        ],
        [
            InlineKeyboardButton(
                "🏆 TOP 10",
                callback_data="top"
            )
        ],
        [
            InlineKeyboardButton(
                "📊 JAMI FOYDALANUVCHILAR",
                callback_data="total"
            )
        ]
    ])


def admin_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📊 STATISTIKA",
                callback_data="total"
            )
        ],
        [
            InlineKeyboardButton(
                "🏠 ASOSIY MENYU",
                callback_data="home"
            )
        ]
    ])


async def show_menu(update):
    count = total_users()

    text = (
        "🟢 LINEMEGA\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"👥 Jami foydalanuvchilar: {count:,}\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "✨ Xush kelibsiz!\n\n"
        f"🎁 SOVG'A: {REWARD}\n"
        "👥 5 ta yangi foydalanuvchini taklif qiling.\n"
        "🔗 Shaxsiy havolangiz orqali do'stlaringizni taklif qiling.\n\n"
        "🟢 LINEMEGA PREMIUM"
    )

    await update.message.reply_text(
        text,
        reply_markup=main_keyboard()
    )


# =================================
# TELEFON QABUL QILISH
# =================================

async def receive_contact(update, context):
    user = update.effective_user
    contact = update.message.contact

    # Faqat foydalanuvchining o'z raqami qabul qilinadi
    if not contact or contact.user_id != user.id:
        await update.message.reply_text(
            "⚠️ Iltimos, faqat o'zingizning raqamingizni "
            "yashil telefon tugmasi orqali ulashing.",
            reply_markup=phone_keyboard()
        )
        return

    current = get_user(user.id)

    if not current:
        await update.message.reply_text(
            "Avval /start buyrug'ini bosing."
        )
        return

    with connect() as con:
        con.execute("""
            UPDATE users
            SET phone_number=?,
                username=?,
                first_name=?
            WHERE user_id=?
        """, (
            contact.phone_number,
            user.username or "",
            user.first_name or "",
            user.id
        ))

    await update.message.reply_text(
        "✅ TELEFON RAQAMINGIZ QABUL QILINDI!\n\n"
        "🟢 LINEMEGA ga xush kelibsiz.",
        reply_markup=ReplyKeyboardRemove()
    )

    # Adminga telefon haqida xabar
    if ADMIN_ID:
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    "📱 YANGI FOYDALANUVCHI!\n\n"
                    f"👤 Ism: {user.first_name}\n"
                    f"🔗 Username: @{user.username or 'yoq'}\n"
                    f"🆔 Telegram ID: {user.id}\n"
                    f"📞 Telefon: {contact.phone_number}"
                )
            )
        except Exception:
            logging.exception("Admin xabari yuborilmadi")

    await show_menu(update)


# =================================
# START
# =================================

async def start(update, context):
    user = update.effective_user
    user_id = user.id

    existing = get_user(user_id)
    referrer_id = None
    admin_notice = None

    if not existing:

        if context.args:
            try:
                possible_id = int(context.args[0])

                if possible_id != user_id and get_user(possible_id):
                    referrer_id = possible_id

            except ValueError:
                pass

        with connect() as con:
            con.execute("""
                INSERT INTO users (
                    user_id,
                    username,
                    first_name,
                    referrer_id
                )
                VALUES (?, ?, ?, ?)
            """, (
                user_id,
                user.username or "",
                user.first_name or "",
                referrer_id
            ))

            if referrer_id:
                con.execute("""
                    UPDATE users
                    SET referrals = referrals + 1
                    WHERE user_id=?
                """, (referrer_id,))

                ref = con.execute("""
                    SELECT referrals, reward_status
                    FROM users
                    WHERE user_id=?
                """, (referrer_id,)).fetchone()

                if (
                    ref
                    and ref[0] >= REFERRAL_TARGET
                    and ref[1] == "locked"
                ):
                    con.execute("""
                        UPDATE users
                        SET reward_status='pending'
                        WHERE user_id=?
                    """, (referrer_id,))

                    referrer = con.execute("""
                        SELECT first_name, username
                        FROM users
                        WHERE user_id=?
                    """, (referrer_id,)).fetchone()

                    admin_notice = (
                        "🔔 YANGI MUKOFOT ARIZASI!\n\n"
                        f"👤 Ism: {referrer[0]}\n"
                        f"🔗 Username: @{referrer[1] or 'yoq'}\n"
                        f"🆔 ID: {referrer_id}\n"
                        f"👥 Referallar: {ref[0]}\n"
                        f"🎁 Mukofot: {REWARD}\n\n"
                        "Ishtirokchi 5 ta referal shartini bajardi."
                    )

    # 5 ta referal bajargan ishtirokchini adminga yuborish
    if admin_notice and ADMIN_ID:
        try:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=admin_notice,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton(
                        "✅ TASDIQLASH",
                        callback_data=f"approve:{referrer_id}"
                    ),
                    InlineKeyboardButton(
                        "❌ RAD ETISH",
                        callback_data=f"reject:{referrer_id}"
                    )
                ]])
            )
        except Exception:
            logging.exception("Mukofot xabari yuborilmadi")

    current = get_user(user_id)

    # Telefon raqami bo'lmasa, faqat telefon tugmasini ko'rsatish
    if not current[6]:
        await ask_phone(update)
    else:
        await show_menu(update)


# =================================
# INLINE TUGMALAR
# =================================

async def buttons(update, context):
    query = update.callback_query
    user_id = query.from_user.id
    data = query.data

    await query.answer()

    # Telefon raqamini yubormagan foydalanuvchiga menyu berilmaydi
    user = get_user(user_id)

    if not user or not user[6]:
        await query.answer(
            "Avval telefon raqamingizni ulashing!",
            show_alert=True
        )
        return

    if data == "home":
        await query.edit_message_text(
            "🟢 LINEMEGA\n"
            "━━━━━━━━━━━━━━━━━━\n"
            f"👥 Jami foydalanuvchilar: {total_users():,}\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            "✨ Asosiy menyu:",
            reply_markup=main_keyboard()
        )

    elif data == "gift":

        referrals = user[4]
        status = user[5]

        if status == "approved":
            message = "✅ Mukofotingiz admin tomonidan tasdiqlangan."

        elif status == "pending":
            message = "⏳ Arizangiz adminga yuborilgan."

        elif status == "rejected":
            message = "❌ Arizangiz rad etilgan."

        else:
            message = (
                f"🎁 MUKOFOT: {REWARD}\n\n"
                f"👥 Referallar: {referrals}/{REFERRAL_TARGET}\n"
                f"🟢 Yana {max(0, REFERRAL_TARGET-referrals)} ta referal kerak."
            )

        await query.edit_message_text(
            message,
            reply_markup=main_keyboard()
        )

    elif data == "link":

        bot_info = await context.bot.get_me()
        link = f"https://t.me/{bot_info.username}?start={user_id}"

        await query.edit_message_text(
            "🔗 SHAXSIY TAKLIF HAVOLANGIZ:\n\n"
            f"{link}\n\n"
            "Do'stlaringizga yuboring!",
            reply_markup=main_keyboard()
        )

    elif data == "stats":

        await query.edit_message_text(
            "👥 REFERAL HISOBOTI\n\n"
            f"🟢 Taklif qilganlaringiz: {user[4]}\n"
            f"🎯 Maqsad: {REFERRAL_TARGET}\n"
            f"🎁 Mukofot: {REWARD}",
            reply_markup=main_keyboard()
        )

    elif data == "top":

        with connect() as con:
            rows = con.execute("""
                SELECT first_name, referrals
                FROM users
                ORDER BY referrals DESC
                LIMIT 10
            """).fetchall()

        message = "🏆 LINEMEGA TOP 10\n\n"

        if rows:
            for i, row in enumerate(rows, 1):
                message += f"{i}. {row[0]} — {row[1]} ta\n"
        else:
            message += "Hozircha ishtirokchilar yo'q."

        await query.edit_message_text(
            message,
            reply_markup=main_keyboard()
        )

    elif data == "total":

        await query.edit_message_text(
            "📊 LINEMEGA STATISTIKA\n\n"
            f"👥 Jami foydalanuvchilar: {total_users():,}",
            reply_markup=main_keyboard()
        )

    # ADMIN TASDIQLASH VA RAD ETISH
    elif data.startswith("approve:") or data.startswith("reject:"):

        if user_id != ADMIN_ID:
            await query.answer(
                "Faqat admin uchun!",
                show_alert=True
            )
            return

        action, target_id = data.split(":")
        target_id = int(target_id)

        target = get_user(target_id)

        if not target or target[5] != "pending":
            await query.edit_message_text(
                "⚠️ Ariza oldin ko'rib chiqilgan."
            )
            return

        if action == "approve":
            status = "approved"
            result = "✅ MUKOFOTINGIZ TASDIQLANDI!"
        else:
            status = "rejected"
            result = "❌ MUKOFOT ARIZANGIZ RAD ETILDI."

        with connect() as con:
            con.execute(
                "UPDATE users SET reward_status=? WHERE user_id=?",
                (status, target_id)
            )

        try:
            await context.bot.send_message(
                chat_id=target_id,
                text=result
            )
        except Exception:
            logging.exception("Ishtirokchiga xabar yuborilmadi")

        await query.edit_message_text(
            "🟢 ARIZA KO'RIB CHIQILDI\n\n"
            f"ID: {target_id}\n"
            f"Holati: {status}"
        )


# =================================
# ADMIN PANEL
# =================================

async def admin(update, context):

    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Ruxsat yo'q.")
        return

    await update.message.reply_text(
        "🟢 LINEMEGA ADMIN PANEL\n\n"
        f"👥 Jami foydalanuvchilar: {total_users():,}",
        reply_markup=admin_keyboard()
    )


# =================================
# BOTNI ISHGA TUSHIRISH
# =================================

def main():

    if not TOKEN or not ADMIN_ID:
        raise ValueError(
            "BOT_TOKEN yoki ADMIN_ID sozlanmagan!"
        )

    init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))

    app.add_handler(
        MessageHandler(
            filters.CONTACT,
            receive_contact
        )
    )

    app.add_handler(
        CallbackQueryHandler(buttons)
    )

    print("LINEMEGA BOT ISHGA TUSHDI!")

    app.run_polling()


if __name__ == "__main__":
    main()

