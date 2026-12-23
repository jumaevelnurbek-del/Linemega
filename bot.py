
import os
import sqlite3
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = os.getenv("ADMIN_ID")

if not BOT_TOKEN or not ADMIN_ID:
    raise ValueError("BOT_TOKEN yoki ADMIN_ID sozlanmagan!")

ADMIN_ID = int(ADMIN_ID)
DB_NAME = "users.db"
REFERRAL_GOAL = 5


# DATABASE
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
            phone_number TEXT,
            referrals INTEGER DEFAULT 0,
            referred_by INTEGER,
            reward_status TEXT DEFAULT 'none',
            phone_notified INTEGER DEFAULT 0
        )
    """)

    con.commit()
    con.close()


def total_users():
    con = db()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    result = cur.fetchone()[0]
    con.close()
    return result


def get_user(user_id):
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT * FROM users WHERE user_id = ?",
        (user_id,)
    )
    result = cur.fetchone()
    con.close()
    return result


def add_user(user_id, username, full_name, referrer=None):
    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT user_id FROM users WHERE user_id = ?",
        (user_id,)
    )
    exists = cur.fetchone()

    if not exists:
        if referrer == user_id:
            referrer = None

        cur.execute("""
            INSERT INTO users
            (user_id, username, full_name, referred_by)
            VALUES (?, ?, ?, ?)
        """, (user_id, username, full_name, referrer))

        if referrer:
            cur.execute("""
                UPDATE users
                SET referrals = referrals + 1
                WHERE user_id = ?
            """, (referrer,))

    else:
        cur.execute("""
            UPDATE users
            SET username = ?, full_name = ?
            WHERE user_id = ?
        """, (username, full_name, user_id))

    con.commit()
    con.close()


def save_phone(user_id, phone):
    con = db()
    cur = con.cursor()

    cur.execute("""
        UPDATE users
        SET phone_number = ?
        WHERE user_id = ?
    """, (phone, user_id))

    con.commit()
    con.close()


def set_phone_notified(user_id):
    con = db()
    cur = con.cursor()
    cur.execute(
        "UPDATE users SET phone_notified = 1 WHERE user_id = ?",
        (user_id,)
    )
    con.commit()
    con.close()


def set_reward_status(user_id, status):
    con = db()
    cur = con.cursor()
    cur.execute(
        "UPDATE users SET reward_status = ? WHERE user_id = ?",
        (status, user_id)
    )
    con.commit()
    con.close()


# KEYBOARDS
def phone_keyboard():
    keyboard = [[
        KeyboardButton(
            "📱 Telefon raqamni ulashish",
            request_contact=True
        )
    ]]
    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,
        one_time_keyboard=True
    )


def main_menu():
    keyboard = [
        [InlineKeyboardButton(
            "🎁 20 000 SO'M SOVG'A",
            callback_data="reward"
        )],
        [InlineKeyboardButton(
            "🔗 SHAXSIY TAKLIF HAVOLAM",
            callback_data="link"
        )],
        [InlineKeyboardButton(
            "👥 REFERALLARIM",
            callback_data="referrals"
        )],
        [InlineKeyboardButton(
            "🏆 TOP 10",
            callback_data="top"
        )],
        [InlineKeyboardButton(
            "📊 JAMI FOYDALANUVCHILAR",
            callback_data="total"
        )],
    ]
    return InlineKeyboardMarkup(keyboard)


def admin_reward_keyboard(user_id):
    keyboard = [[
        InlineKeyboardButton(
            "✅ TASDIQLASH",
            callback_data=f"approve:{user_id}"
        ),
        InlineKeyboardButton(
            "❌ RAD ETISH",
            callback_data=f"reject:{user_id}"
        )
    ]]
    return InlineKeyboardMarkup(keyboard)


# START
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    referrer = None
    if context.args:
        try:
            referrer = int(context.args[0])
        except ValueError:
            referrer = None

    add_user(
        user.id,
        user.username or "",
        user.full_name,
        referrer
    )

    if user.id == ADMIN_ID:
        await update.message.reply_text(
            "🟢 LINEMEGA ADMIN PANEL\n\n"
            "Bot boshqaruviga xush kelibsiz.",
            reply_markup=main_menu()
        )
        return

    data = get_user(user.id)

    if not data[3]:
        await update.message.reply_text(
            "🟢 LINEMEGA\n\n"
            "Botdan foydalanish uchun telefon "
            "raqamingizni ulashing.\n\n"
            "Raqamingiz botda saqlanadi va "
            "administrator tomonidan ko‘riladi.",
            reply_markup=phone_keyboard()
        )
        return

    await show_menu(update, context)


async def show_menu(update, context):
    text = (
        "🟢 LINEMEGA\n\n"
        f"👥 Jami foydalanuvchilar: {total_users():,}\n\n"
        "Quyidagi bo‘limlardan birini tanlang:"
    )

    await update.message.reply_text(
        text,
        reply_markup=ReplyKeyboardRemove()
    )

    await update.message.reply_text(
        "🟢 ASOSIY MENYU",
        reply_markup=main_menu()
    )


# PHONE
async def contact_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    user = update.effective_user
    contact = update.message.contact

    if contact.user_id != user.id:
        await update.message.reply_text(
            "Iltimos, faqat o‘zingizning telefon raqamingizni ulashing.",
            reply_markup=phone_keyboard()
        )
        return

    save_phone(user.id, contact.phone_number)

    data = get_user(user.id)

    if data and not data[7]:
        username = (
            f"@{user.username}"
            if user.username else "Username yo‘q"
        )

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                "📱 YANGI TELEFON RAQAM\n\n"
                f"👤 Ism: {user.full_name}\n"
                f"🔗 Username: {username}\n"
                f"🆔 ID: {user.id}\n"
                f"📞 Telefon: {contact.phone_number}"
            )
        )

        set_phone_notified(user.id)

    await update.message.reply_text(
        "✅ Rahmat! Ro‘yxatdan o‘tish yakunlandi.",
        reply_markup=ReplyKeyboardRemove()
    )

    await update.message.reply_text(
        "🟢 LINEMEGA ASOSIY MENYU",
        reply_markup=main_menu()
    )


# BUTTONS
async def button_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    user_id = query.from_user.id
    data = query.data

    await query.answer()

    user = get_user(user_id)

    if data.startswith("approve:") or data.startswith("reject:"):
        if user_id != ADMIN_ID:
            await query.answer("Ruxsat yo‘q!", show_alert=True)
            return

        action, target_id = data.split(":")
        target_id = int(target_id)
        target = get_user(target_id)

        if not target:
            await query.edit_message_text("Foydalanuvchi topilmadi.")
            return

        if action == "approve":
            set_reward_status(target_id, "approved")
            await context.bot.send_message(
                target_id,
                "🎉 Tabriklaymiz! Sovg‘angiz administrator tomonidan tasdiqlandi."
            )
            await query.edit_message_text(
                f"✅ {target[2]} uchun sovg‘a tasdiqlandi."
            )
        else:
            set_reward_status(target_id, "rejected")
            await context.bot.send_message(
                target_id,
                "❌ Sovg‘a so‘rovingiz rad etildi. Batafsil ma’lumot uchun administratorga murojaat qiling."
            )
            await query.edit_message_text(
                f"❌ {target[2]} so‘rovi rad etildi."
            )
        return

    if not user:
        await query.edit_message_text(
            "Avval /start buyrug‘ini yuboring."
        )
        return

    if user_id != ADMIN_ID and not user[3]:
        await query.edit_message_text(
            "Davom etish uchun avval telefon raqamingizni ulashing."
        )
        return

    if data == "reward":
        referrals = user[4]
        status = user[6]

        if referrals < REFERRAL_GOAL:
            await query.edit_message_text(
                "🎁 20 000 SO'M SOVG'A\n\n"
                f"👥 Sizning referallaringiz: {referrals}/{REFERRAL_GOAL}\n\n"
                "Sovg‘a so‘rovini yuborish uchun "
                "5 ta yangi foydalanuvchini taklif qiling.",
                reply_markup=main_menu()
            )
        elif status == "pending":
            await query.edit_message_text(
                "⏳ Sovg‘a so‘rovingiz administrator tomonidan ko‘rib chiqilmoqda.",
                reply_markup=main_menu()
            )
        elif status == "approved":
            await query.edit_message_text(
                "✅ Sovg‘angiz tasdiqlangan.",
                reply_markup=main_menu()
            )
        elif status == "rejected":
            await query.edit_message_text(
                "❌ Oldingi so‘rovingiz rad etilgan. Administrator bilan bog‘laning.",
                reply_markup=main_menu()
            )
        else:
            set_reward_status(user_id, "pending")

            username = (
                f"@{query.from_user.username}"
                if query.from_user.username else "Username yo‘q"
            )

            await context.bot.send_message(
                ADMIN_ID,
                "🎁 YANGI SOVG‘A SO‘ROVI\n\n"
                f"👤 Ism: {query.from_user.full_name}\n"
                f"🔗 Username: {username}\n"
                f"🆔 ID: {user_id}\n"
                f"👥 Referallar: {referrals}",
                reply_markup=admin_reward_keyboard(user_id)
            )

            await query.edit_message_text(
                "✅ So‘rovingiz adminga yuborildi.",
                reply_markup=main_menu()
            )

    elif data == "link":
        bot = await context.bot.get_me()
        link = f"https://t.me/{bot.username}?start={user_id}"

        await query.edit_message_text(
            "🔗 SHAXSIY TAKLIF HAVOLANGIZ\n\n"
            f"{link}\n\n"
            "Do‘stlaringizga yuboring. "
            "5 ta yangi foydalanuvchi taklif qiling!",
            reply_markup=main_menu()
        )

    elif data == "referrals":
        await query.edit_message_text(
            "👥 REFERALLARIM\n\n"
            f"🟢 Taklif qilganlaringiz: {user[4]}\n"
            f"🎯 Maqsad: {REFERRAL_GOAL} ta",
            reply_markup=main_menu()
        )

    elif data == "total":
        await query.edit_message_text(
            "📊 JAMI FOYDALANUVCHILAR\n\n"
            f"👥 {total_users():,} ta foydalanuvchi",
            reply_markup=main_menu()
        )

    elif data == "top":
        con = db()
        cur = con.cursor()
        cur.execute("""
            SELECT full_name, referrals
            FROM users
            ORDER BY referrals DESC
            LIMIT 10
        """)
        rows = cur.fetchall()
        con.close()

        text = "🏆 TOP 10 REFERALCHILAR\n\n"

        for i, row in enumerate(rows, start=1):
            text += f"{i}. {row[0]} — {row[1]} ta\n"

        await query.edit_message_text(
            text,
            reply_markup=main_menu()
        )


# ERROR HANDLER
async def error_handler(update, context):
    print("Xatolik:", context.error)


# MAIN
def main():
    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(
        MessageHandler(filters.CONTACT, contact_handler)
    )
    app.add_handler(
        CallbackQueryHandler(button_handler)
    )

    app.add_error_handler(error_handler)

    print("LINEMEGA BOT ISHGA TUSHDI!")
    app.run_polling()


if __name__ == "__main__":
    main()
