
import os
import sqlite3
import logging
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes
)

# =========================
# SOZLAMALAR
# =========================

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

DB_NAME = "users.db"
REFERRAL_TARGET = 5
REWARD = "20 000 so'm"

# =========================
# DATABASE
# =========================

def db():
    return sqlite3.connect(DB_NAME)

def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                referrer_id INTEGER,
                referrals INTEGER DEFAULT 0,
                reward_status TEXT DEFAULT 'locked'
            )
        """)

def get_user(user_id):
    with db() as con:
        return con.execute(
            "SELECT * FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()

def total_users():
    with db() as con:
        return con.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

# =========================
# KLAVIATURA
# =========================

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
                "📊 UMUMIY STATISTIKA",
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

# =========================
# START
# =========================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    existing = get_user(user_id)

    if not existing:
        referrer_id = None

        if context.args:
            try:
                possible_ref = int(context.args[0])

                if possible_ref != user_id and get_user(possible_ref):
                    referrer_id = possible_ref

            except ValueError:
                pass

        with db() as con:
            con.execute("""
                INSERT INTO users
                (user_id, username, first_name, referrer_id)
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
                    FROM users WHERE user_id=?
                """, (referrer_id,)).fetchone()

                if ref and ref[0] >= REFERRAL_TARGET and ref[1] == "locked":
                    con.execute("""
                        UPDATE users
                        SET reward_status='pending'
                        WHERE user_id=?
                    """, (referrer_id,))

                    try:
                        await context.bot.send_message(
                            chat_id=ADMIN_ID,
                            text=(
                                "🔔 YANGI MUKOFOT ARIZASI!\n\n"
                                f"👤 Ism: {user.first_name if False else get_user(referrer_id)[2]}\n"
                                f"🆔 Telegram ID: {referrer_id}\n"
                                f"👥 Referallar: {ref[0]}\n"
                                f"🎁 Mukofot: {REWARD}\n\n"
                                "Ishtirokchi 5 ta referal shartini bajardi."
                            ),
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
                        logging.exception("Adminga xabar yuborilmadi")

    bot_info = await context.bot.get_me()
    link = f"https://t.me/{bot_info.username}?start={user_id}"

    await update.message.reply_text(
        "🟢 LINEMEGA\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "✨ Xush kelibsiz!\n\n"
        "🎁 20 000 SO'M SOVG'A\n"
        "👥 5 ta yangi referal taklif qiling.\n"
        "🔗 Shaxsiy havolangiz orqali do'stlaringizni taklif qiling.\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🟢 LINEMEGA PREMIUM",
        reply_markup=main_keyboard()
    )

# =========================
# TUGMALAR
# =========================

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = query.data

    if data == "home":
        await query.edit_message_text(
            "🟢 LINEMEGA\n\nAsosiy menyu:",
            reply_markup=main_keyboard()
        )

    elif data == "gift":
        user = get_user(user_id)

        if not user:
            await query.edit_message_text("Avval /start bosing.")
            return

        referrals = user[4]
        status = user[5]

        if status == "approved":
            message = "✅ Mukofotingiz admin tomonidan tasdiqlangan."
        elif status == "pending":
            message = "⏳ Arizangiz adminga yuborilgan. Javob kutilmoqda."
        elif status == "rejected":
            message = "❌ Arizangiz admin tomonidan rad etilgan."
        elif referrals >= REFERRAL_TARGET:
            message = "⏳ Arizangiz tekshirilmoqda."
        else:
            message = (
                f"🎁 MUKOFOT: {REWARD}\n\n"
                f"👥 Sizning referallaringiz: {referrals}/{REFERRAL_TARGET}\n"
                f"🟢 Yana {REFERRAL_TARGET-referrals} ta yangi referal kerak."
            )

        await query.edit_message_text(
            message,
            reply_markup=main_keyboard()
        )

    elif data == "link":
        bot_info = await context.bot.get_me()
        link = f"https://t.me/{bot_info.username}?start={user_id}"

        await query.edit_message_text(
            "🔗 SIZNING SHAXSIY TAKLIF HAVOLANGIZ:\n\n"
            f"{link}\n\n"
            "🟢 Ushbu havolani do'stlaringizga yuboring.",
            reply_markup=main_keyboard()
        )

    elif data == "stats":
        user = get_user(user_id)

        if not user:
            await query.edit_message_text("Avval /start bosing.")
            return

        await query.edit_message_text(
            "👥 REFERAL HISOBOTI\n\n"
            f"🟢 Taklif qilganlaringiz: {user[4]}\n"
            f"🎯 Maqsad: {REFERRAL_TARGET}\n"
            f"🎁 Mukofot: {REWARD}",
            reply_markup=main_keyboard()
        )

    elif data == "total":
        if user_id != ADMIN_ID:
            await query.answer("Bu bo'lim faqat admin uchun!", show_alert=True)
            return

        await query.edit_message_text(
            "📊 LINEMEGA STATISTIKA\n\n"
            f"👥 Jami foydalanuvchilar: {total_users()}",
            reply_markup=admin_keyboard()
        )

    elif data == "top":
        with db() as con:
            rows = con.execute("""
                SELECT first_name, referrals
                FROM users
                ORDER BY referrals DESC
                LIMIT 10
            """).fetchall()

        message = "🏆 LINEMEGA TOP 10\n\n"

        if not rows:
            message += "Hozircha ishtirokchilar yo'q."
        else:
            for i, row in enumerate(rows, 1):
                message += f"{i}. {row[0]} — {row[1]} ta\n"

        await query.edit_message_text(
            message,
            reply_markup=main_keyboard()
        )

    elif data.startswith("approve:") or data.startswith("reject:"):
        if user_id != ADMIN_ID:
            await query.answer("Ruxsat yo'q!", show_alert=True)
            return

        action, target_id = data.split(":")
        target_id = int(target_id)

        target = get_user(target_id)

        if not target or target[5] != "pending":
            await query.edit_message_text(
                "⚠️ Bu ariza allaqachon ko'rib chiqilgan."
            )
            return

        if action == "approve":
            new_status = "approved"
            result = "✅ MUKOFOTINGIZ TASDIQLANDI!"
        else:
            new_status = "rejected"
            result = "❌ MUKOFOT ARIZANGIZ RAD ETILDI."

        with db() as con:
            con.execute(
                "UPDATE users SET reward_status=? WHERE user_id=?",
                (new_status, target_id)
            )

        await context.bot.send_message(
            chat_id=target_id,
            text=result
        )

        await query.edit_message_text(
            f"🟢 Ariza ko'rib chiqildi.\n\n"
            f"ID: {target_id}\n"
            f"Holati: {new_status}"
        )

# =========================
# ADMIN BUYRUG'I
# =========================

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Ruxsat yo'q.")
        return

    await update.message.reply_text(
        "🟢 LINEMEGA ADMIN PANEL\n\n"
        f"👥 Jami foydalanuvchilar: {total_users()}",
        reply_markup=admin_keyboard()
    )

# =========================
# ISHGA TUSHIRISH
# =========================

def main():
    if not TOKEN or not ADMIN_ID:
        raise ValueError(
            "BOT_TOKEN yoki ADMIN_ID sozlanmagan!"
        )

    init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CallbackQueryHandler(buttons))

    print("LINEMEGA BOT ISHGA TUSHDI!")

    app.run_polling()

if __name__ == "__main__":
    main()
